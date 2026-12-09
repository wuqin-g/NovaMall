from typing import Literal
from pydantic import BaseModel,ConfigDict
from app.schemas.common import UtcDateTime








class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:int
    username:str
    email:str
    nickname:str|None
    avatar:str|None
    role:Literal["user","admin"]
    status:int
    last_login_at:UtcDateTime|None
    created_at:UtcDateTime


class UserStatusUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status:Literal[0,1]

