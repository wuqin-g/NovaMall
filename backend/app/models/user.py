from datetime import datetime
from sqlalchemy import String, DateTime, Index, text
from sqlalchemy.dialects.mysql import TINYINT, BIGINT
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from app.db.base import Base, PKMixin, TimestampMixin


# 用户表
class User(Base,PKMixin,TimestampMixin):
    __tablename__ = "users"

    username:Mapped[str]=mapped_column(String(50),nullable=False,unique=True,comment="登录名")
    email:Mapped[str]=mapped_column(String(100),nullable=False,unique=True,comment="邮箱")
    phone:Mapped[str|None]=mapped_column(String(20),unique=True,comment="手机号")
    password_hash:Mapped[str]=mapped_column(String(255),nullable=False,comment="bcrypt 哈希，60 字符，$2b$12$ 开头")
    nickname:Mapped[str|None]=mapped_column(String(50),comment="昵称")
    avatar:Mapped[str|None]=mapped_column(String(255),comment="头像URL")
    role:Mapped[str]=mapped_column(String(20),nullable=False,default="user",server_default="user",comment="user/admin")
    status:Mapped[int]=mapped_column(TINYINT,nullable=False,default=1,server_default=text("1"),comment="1正常0禁用")
    last_login_at:Mapped[datetime|None]=mapped_column(DateTime)













