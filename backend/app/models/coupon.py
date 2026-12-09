import decimal
from datetime import datetime

from sqlalchemy import String, DECIMAL, text, DATETIME, Index,ForeignKeyConstraint
from sqlalchemy.dialects.mysql import INTEGER, TINYINT,BIGINT
from sqlalchemy.orm import Mapped, relationship,mapped_column


from app.db.base import Base, TimestampMixin, PKMixin


# 优惠卷模板
class Coupon(Base,TimestampMixin):
    __tablename__ = "coupons"

    __table_args__ = (
        Index("idx_coupons_active","is_active","start_at","end_at"),
    )

    id: Mapped[int] = mapped_column (INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False, comment="full_reduction满减/discount 折扣 ")
    threshold: Mapped[decimal.Decimal] = mapped_column(DECIMAL(10, 2), nullable=False, server_default=text("0.00"), comment="使用门槛")
    amount: Mapped[decimal.Decimal | None] = mapped_column(DECIMAL(10, 2), comment="满减金额,type=full_reduction")
    discount: Mapped[decimal.Decimal | None] = mapped_column(DECIMAL(3, 2), comment="折扣率, 0.85=8.5折, type=discount")
    max_discount: Mapped[decimal.Decimal | None] = mapped_column(DECIMAL(10, 2), comment="折扣券最高抵扣,NULL封顶")
    total_count: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, comment="发行总量")
    received_count: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, server_default=text("0"),
    comment="己领取数")
    per_user_limit: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False, server_default=text("1"), comment="每人限领")
    start_at: Mapped[datetime] = mapped_column(DATETIME, nullable=False)
    end_at: Mapped[datetime] = mapped_column(DATETIME, nullable=False)
    is_active: Mapped[int] = mapped_column(TINYINT, nullable=False, server_default=text("1"))


# 用户持有的卷
class UserCoupon(Base,PKMixin,TimestampMixin):
    __tablename__ = "user_coupons"

    __table_args__ = (
        Index("idx_user_coupons_user","user_id","status"),
        Index("idx_user_coupons_coupon","coupon_id"),
        Index("idx_user_coupons_expire","status","expired_at"),
        ForeignKeyConstraint(["coupon_id"],["coupons.id"],name="fk_user_coupons_coupon")
    )

    user_id:Mapped[int]=mapped_column(BIGINT(unsigned=True),nullable=False)
    coupon_id:Mapped[int]=mapped_column(INTEGER(unsigned=True),nullable=False)
    status:Mapped[str]=mapped_column(String(20),nullable=False,server_default="unused",comment="unused/used/expired")
    order_id:Mapped[int|None]=mapped_column(BIGINT(unsigned=True),comment="使用它的订单")
    received_at:Mapped[datetime]=mapped_column(DATETIME,nullable=False)
    used_at:Mapped[datetime|None]=mapped_column(DATETIME)
    expired_at:Mapped[datetime]=mapped_column(DATETIME,nullable=False,comment="冗余卷的end_at,方便直接查过期")
    coupon:Mapped["Coupon"]=relationship()













