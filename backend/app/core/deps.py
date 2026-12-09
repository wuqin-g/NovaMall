import jwt
from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession
from collections.abc import AsyncGenerator

from fastapi import Request, Depends, Header
from typing import Annotated

from app.core.exceptions import BizError, ErrorCode
from app.core.redis import token_blacklist_key
from app.core.security import decode_token, ACCESS_TOKEN_TYPE
from app.db.session import AsyncSessionLocal
from app.models import User

# 异步生成器
async def get_db()->AsyncGenerator[AsyncSession,None]:
    # async with 异步上下文管理器。代码块结束时，自动执行 await session.close ()，释放数据库连接回连接池
    async with AsyncSessionLocal() as session:
        try:
            # yield 暂停函数，把 session 交给路由函数执行
            yield session
        except Exception:
            await session.rollback()  # 报错就回滚
            raise

# 每次有客户端（浏览器、App）向你的 FastAPI 发送一个 HTTP 请求，
# FastAPI（底层是 Starlette）都会自动创建一个全新的 Request 对象。
async def get_redis(request:Request):
    # 复用lifespan 里面建好的连接池，而不是每个请求新建
    return request.app.state.redis


async def get_access_payload(
        # 从 HTTP 请求头中提取 Authorization 字段，类型为 str | None
        authorization: Annotated[str | None, Header()] = None,
        redis=Depends(get_redis),
) -> dict:
    """只回答「这个 access token 是不是真的、有没有被登出」，返回 payload。"""
    # startswith() 判断字符串是否以指定文本开头
    if not authorization or not authorization.startswith("Bearer"):
        raise BizError(ErrorCode.UNAUTHORIZED, "缺少或格式错误的凭证", http_status=401)
    try:
        # removeprefix() 移除开头指定前缀
        payload = decode_token(authorization.removeprefix("Bearer "), ACCESS_TOKEN_TYPE)
    except jwt.InvalidTokenError:
        raise BizError(ErrorCode.UNAUTHORIZED, "无效的登录凭证", http_status=401)
    # 检查该 Key 是否存在于 Redis 中。如果存在，说明该 Token 已被登出，抛出异常
    if await redis.exists(token_blacklist_key(payload["jti"])):
        raise BizError(ErrorCode.UNAUTHORIZED, "凭证已失效", http_status=401)
    return payload


async def get_current_user(
        db: AsyncSession = Depends(get_db),
        payload: dict = Depends(get_access_payload),
):
    # 根据用户id查询
    user = await db.get(User, int(payload["sub"]))
    # 查看是否被封禁
    if user is None or user.status != 1:
        raise BizError(ErrorCode.UNAUTHORIZED, "用户不存在或已禁用", http_status=401)
    return user


# 依赖注入要求无参数 闭包携带角色参数，实现权限校验。
def require_role(*roles: str):
    # 依赖注入获取当前用户的信息
    async def checker(user: User = Depends(get_current_user)):
        # 判断用户是否为管理员
        if user.role not in roles:
            raise BizError(ErrorCode.FORBIDDEN, "无权限", http_status=403)
        return user
    return checker

require_admin=require_role("admin")



DbSession=Annotated[AsyncSession,Depends(get_db)]
RedisDep=Annotated["Redis",Depends(get_redis)]
CurrentUser=Annotated[User,Depends(get_current_user)]


async def get_current_user_optional(
    db:DbSession,
    redis:RedisDep,
    authorization:Annotated[str|None,Header()]=None
)->User|None:
    try:
        payload=await get_access_payload(
            authorization=authorization,
            redis=redis
        )
        return await get_current_user(db=db,payload=payload)
    except BizError as exc:
        if exc.http_status==401:
            return None
        raise

OptionalUser=Annotated[
    User|None,
    Depends(get_current_user_optional)
]


async def get_arq(request:Request)->ArqRedis:
    return request.app.state.arq_pool

ArqDep=Annotated[ArqRedis,Depends(get_arq)]