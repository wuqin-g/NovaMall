import time
import jwt
from sqlalchemy.exc import IntegrityError
from app.core.config import settings
from app.core.deps import DbSession
from app.core.exceptions import BizError, ErrorCode
from app.core.redis import login_fail_key, refresh_token_key, token_blacklist_key
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token, DUMMY_HASH, \
    decode_token, REFRESH_TOKEN_TYPE
from app.crud.user import get_by_username, get_by_email, create, touch_last_login
from app.models import User
from app.schemas.user import RegisterRequest, LoginRequest, UserOut, LoginResult, TokenPair


# 注册
async def register(data:RegisterRequest,db:DbSession)->UserOut:
    # 查询昵称是否重复
    if await get_by_username(db,data.username):
        raise BizError(code=ErrorCode.USERNAME_TAKEN,message="用户昵称已存在",http_status=400)
    # 查询邮箱是否重复
    if await get_by_email(db,data.email):
        raise BizError(code=ErrorCode.EMAIL_TAKEN,message="邮箱已被使用",http_status=400)
    # 尝试往数据库写入新用户
    try:
        # 密码先哈希处理后存入
        db_user = await create(db, data.username, data.email, hash_password(data.password), data.nickname)
    except IntegrityError:
        raise BizError(code=ErrorCode.USERNAME_TAKEN, message="用户名已存在", http_status=400)
    # 从模板类中获取信息返回
    result = UserOut.model_validate(db_user)
    return result

# 登录
async def login(db:DbSession,redis,data:LoginRequest)->LoginResult:
    # 根据用户名称在数据库查找用户信息
    user: User|None = await get_by_username(db,data.username)
    # 用户名称不存在，报错
    if user is None:
        verify_password(data.password, DUMMY_HASH)  # 返回值不要，只要这份耗时，反正计时器攻击
        raise BizError(ErrorCode.BAD_CREDENTIALS, message="用户名或密码错误", http_status=400)

    # 校验密码是否正确，错误增加错误计数，设置TTl 15分钟
    if not verify_password(data.password,user.password_hash):
        key = login_fail_key(data.username)
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, 900)
        if count > 5:
            raise BizError(ErrorCode.LOGIN_TOO_MANY_FAILURES, message="登录失败次数过多，请15分钟后再试",http_status=429)
        raise BizError(code=ErrorCode.BAD_CREDENTIALS, message="用户名或密码错误", http_status=400)

    # 查询用户状态 是否封禁？（1为正常，0为封禁）
    if user.status!=1:
        raise BizError(code=ErrorCode.USER_DISABLED,message="账号已被封禁",http_status=403)

    # 签双token+写白名单
    access_token,_=create_access_token(user.id)
    refresh_token,refresh_jti=create_refresh_token(user.id)
    # setex（key,time,value)
    await redis.setex(
        refresh_token_key(user.id,refresh_jti),
        settings.REFRESH_TOKEN_EXPIRE_DAYS*86400,
        "1"
    )

    # del失败计数
    await redis.delete(login_fail_key(data.username))

    # 更新登录时间
    await touch_last_login(db,user)

    return LoginResult(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user)
    )


async def refresh(db:DbSession,redis,refresh_token:str)->TokenPair:
    # 签名校验：失败/过期 1002
    try:
        # 解析token
        payload=decode_token(refresh_token,REFRESH_TOKEN_TYPE)
    except jwt.InvalidTokenError:
        raise BizError(ErrorCode.UNAUTHORIZED,message="无效的登录凭证",http_status=401)

    user_id=int(payload["sub"])
    jti=payload["jti"]

    # 白名单校验：签名对不代表没登出
    if not await redis.exists(refresh_token_key(user_id,jti)):
        # ★ 签名有效但白名单没有 → 这个 refresh 要么用过，要么被盗。
        #   清空该用户所有设备的 refresh token，强制重新登录。
        await _revoke_all_refresh_tokens(redis,user_id)
        raise BizError(code=ErrorCode.TOKEN_EXPIRED,message="登录状态已失效，请重新登录",http_status=401)


    # 用户状态：被禁用了也不给换
    user = await db.get(User, user_id)
    if user is None or user.status != 1:
        await _revoke_all_refresh_tokens(redis,user_id)
        raise BizError(code=ErrorCode.USER_DISABLED, message="账号已被封禁", http_status=403)

    # 轮换
    access_token,_=create_access_token(user_id)
    new_refresh, new_jti = create_refresh_token(user_id)
    # Pipeline 允许你把多个命令打包，一次性发送给 Redis 服务器，执行完后再一次性把结果返回。
    # transaction（事务） 确保不会被其他客户端的命令插队 原子性（要么全部执行，要么都不执行）
    async with redis.pipeline(transaction=True) as pipe:
        pipe.delete(refresh_token_key(user_id,jti))
        pipe.setex(
            refresh_token_key(user_id, new_jti),
            settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            "1",
        )
        # 将命令打包发送给 Redis 并执行的地方
        await pipe.execute()

    return TokenPair(
        access_token=access_token,
        refresh_token=new_refresh,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES*60
    )

async def _revoke_all_refresh_tokens(redis,user_id:int)->None:
    # 删除该用户所有设备的refresh token 键名带user_id 就是为了这一步能SCAN
    pattern=f"auth:refresh:{user_id}:*"
    cursor=0
    while True:
        # keys 会阻塞  scan不会
        # KEYS 是同步阻塞的。SCAN 采用渐进式遍历。每次只返回一小部分数据，不会阻塞主线程。
        # scan 返回新的游标和key列表
        cursor,keys=await  redis.scan(cursor=cursor,match=pattern,count=100)
        if keys:
            await redis.delete(*keys)
        if cursor==0:
            break
# 登出
async def logout(redis, user_id: int, payload: dict, refresh_token: str | None) -> None:
    # access 拉黑：TTL 必须是「剩余有效期」，不能无脑 7 天
    remaining = int(payload["exp"] - time.time())
    if remaining > 0:
        await redis.setex(token_blacklist_key(payload["jti"]), remaining, "1")

    # refresh 出白名单
    if not refresh_token:
        return
    try:
        refresh_payload = decode_token(refresh_token, REFRESH_TOKEN_TYPE)
    except jwt.InvalidTokenError:
        return  # 无效或已过期，没东西可删
    await redis.delete(refresh_token_key(user_id, refresh_payload["jti"]))













