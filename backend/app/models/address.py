from sqlalchemy.dialects.mysql import BIGINT,TINYINT
from app.db.base import Base,PKMixin,TimestampMixin
from sqlalchemy import Index,String,text
from sqlalchemy.orm import Mapped,mapped_column



# 收货地址
class UserAddress(Base,PKMixin,TimestampMixin):
    __tablename__ = "user_addresses"

    # 创建索引
    __table_args__ = (
        Index('idx_addresses_user',"user_id","is_default"),
    )

    user_id:Mapped[int]=mapped_column(BIGINT(unsigned=True),nullable=False,)
    receiver_name:Mapped[str]=mapped_column(String(50),nullable=False,comment="收货人")
    receiver_phone:Mapped[str]=mapped_column(String(20),nullable=False,comment="收货电话")
    province:Mapped[str]=mapped_column(String(50),nullable=False,)
    city:Mapped[str]=mapped_column(String(50),nullable=False,)
    district:Mapped[str]=mapped_column(String(50),nullable=False,)
    detail:Mapped[str]=mapped_column(String(255),nullable=False,comment="详细地址")
    postal_code:Mapped[str|None]=mapped_column(String(10))
    is_default:Mapped[int]=mapped_column(TINYINT,default=0,server_default=text("0"),nullable=False,comment="1默认地址")