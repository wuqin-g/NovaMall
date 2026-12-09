from datetime import timedelta, timezone, datetime
from uuid import uuid4
# bcrypt 是一种专门用于密码存储的慢哈希算法
import bcrypt
import jwt
from app.core.config import settings


# bcrypt 的 cost factor（代价因子 / 工作因子）
BCRYPT_ROUNDS=12
# 密码最长字节72
MAX_PASSWORD_BYTES=72

ACCESS_TOKEN_TYPE="access"
REFRESH_TOKEN_TYPE="refresh"

# 假密码哈希
DUMMY_HASH = bcrypt.hashpw(
    # b 字节串
      b"novamall-dummy-password", bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
  ).decode("utf-8")


def hash_password(password:str):
     """ 把明文密码哈希成60字节字符"""
     # 将密码字符转为utf-8字节
     # bcrypt 只接收 字节
     raw=password.encode("utf-8")
     # 密码字节不能超过72字节
     if len(raw)>MAX_PASSWORD_BYTES:
         raise ValueError(f"密码超过{MAX_PASSWORD_BYTES}字节，无法哈希")

     # 生成随机盐
     salt=bcrypt.gensalt(rounds=BCRYPT_ROUNDS)

     # 使用bcrypt 算法计算密码哈希
     hashed:bytes=bcrypt.hashpw(raw,salt)

     # 存进Mysql的VARCHAR(255)的是str,不是bytes
     # 字节转字符
     return hashed.decode("utf-8")

def verify_password(password:str,password_hash:str):
    """ 校验明文密码是否匹配哈希。任何异常都当作【不匹配】"""
    try:
        # 校验密码 返回布尔值
        return bcrypt.checkpw(
            password.encode("utf-8"),
            password_hash.encode("utf-8")
        )
    except (ValueError, AttributeError, TypeError):
        # 数据库哈希串损坏/不是合法bcrypt格式时,抛出异常
        return False

def _create_token(subject:int,token_type:str,expires_delta:timedelta):
    """ 签发token,返回（token字符串，jti).jti供上层写白名单/黑名单用"""
    # 获取utc时间
    now=datetime.now(timezone.utc)
    # uuid4() 生成随机数字
    # .hex 去掉斜杠
    jti=uuid4().hex
    payload={
        "sub":str(subject),     # 主体，用户id ,jwt规范sub为str类型
        "type":token_type,      # 状态 access refresh
        "jti":jti,              # JWT ID  用于黑名单
        "iat":now,              # 签发时间
        "exp":now+expires_delta # 过期时间
    }
    # 使用配置文件中的密钥与算法对 payload 做签名，生成 JWT 字符串（header.payload.signature）
    token=jwt.encode(payload,settings.JWT_SECRET_KEY,algorithm=settings.JWT_ALGORITHM)
    return token,jti

# 创建短token
def create_access_token(user_id:int):
    return _create_token(
        user_id,ACCESS_TOKEN_TYPE,
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

# 创建长token
def create_refresh_token(user_id:int):
    return _create_token(
        user_id,REFRESH_TOKEN_TYPE,
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

def decode_token(token:str,expected_type:str|None=None):
    """
    解析并校验token。
    成功返回payload;失败抛jwt.ExpiredSignatureError或jwt.InvalidTokenError
    调用方负责把这两类异常翻译成业务错误码。
    """
    payload=jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require":["exp","sub","type"]}    # 强制要求 payload 必须包含这 3 个字段
    )
    # 校验类型 access refresh
    if expected_type is not None and payload["type"]!=expected_type:
        raise jwt.InvalidTokenError(
            f"token类型不对：期望{expected_type},实际{payload['type']}"
        )
    return payload






