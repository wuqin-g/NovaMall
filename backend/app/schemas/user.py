from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.core.security import MAX_PASSWORD_BYTES

# 注册请求
class RegisterRequest(BaseModel):

    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_]+$")
    email: EmailStr = Field(max_length=100)
    password: str = Field(min_length=6)
    confirm_password: str
    nickname: str | None = Field(default=None, max_length=50)

    # 密码超长
    # 当 pydantic 校验 password 时会调用下面这个方法
    @field_validator("password")
    # @classmethod 是 Pydantic v2 的要求，field_validator 装饰的方法必须是类方法。
    @classmethod
    def _check_password_bytes(cls, v: str) -> str:
        # 将字符串转为utf-8字节
        if len(v.encode("utf-8"))>MAX_PASSWORD_BYTES:
            raise ValueError(f"密码的字节不能超过{MAX_PASSWORD_BYTES}字节")
        # 返回值会被赋回字段，所以必须 return v。
        return v

    # 两次密码不一致
    # 所有字段都校验通过之后，对整个模型实例做一次整体校验。
    @model_validator(mode="after")
    def _check_passwords_match(self):
        if self.password!=self.confirm_password:
            raise ValueError("两次输入的密码不一样")
        # 最后必须 return self，否则 Pydantic 会报错。
        return self


# 用户登录
class LoginRequest(BaseModel):
    username: str
    password: str

# token刷新
class RefreshRequest(BaseModel):
    refresh_token: str

# 用户登出
class LogoutRequest(BaseModel):
    refresh_token: str | None = None

# 用户信息
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    nickname: str | None = None
    avatar: str | None = None
    role: Literal["user", "admin"]
    status: int
    last_login_at: datetime | None = None
    created_at: datetime

# 返回token
class TokenPair(BaseModel):
    access_token: str   # 访问令牌
    refresh_token: str  # 刷新令牌
    token_type: str     # 令牌类型
    expires_in: int     # access_token 有效期

# 登录成功后的响应体。
class LoginResult(TokenPair):
    user: UserOut



class UserProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:int
    username:str
    email:str
    phone:str|None=None
    nickname:str|None=None
    avatar:str|None=None
    role:str
    status:int
    last_login_at:datetime|None=None
    created_at:datetime

class UserUpdateIn(BaseModel):
    nickname:str|None=Field(default=None,min_length=1,max_length=50)
    avatar:str|None=Field(default=None,max_length=255)
    email: EmailStr | None =Field(default=None,max_length=100)



