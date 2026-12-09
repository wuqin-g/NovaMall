from datetime import datetime, timedelta
import decimal
from typing import Any
from sqlalchemy import String, text, DATETIME, UniqueConstraint, Index,ForeignKeyConstraint
from sqlalchemy.dialects.mysql import BIGINT, DECIMAL, JSON,INTEGER
from sqlalchemy.orm import Mapped, mapped_column,relationship

from app.db.base import Base,PKMixin,TimestampMixin

EXPIRY_MINUTES=30


class Order(Base,PKMixin,TimestampMixin):
    __tablename__ = "orders"

    __table_args__ = (
        UniqueConstraint("order_no",name="uk_orders_order_no"),
        Index("idx_orders_user","user_id","status","created_at"),
        Index("idx_orders_timeout","status","created_at"),
        Index("idx_orders_paid_at","paid_at")

    )

    order_no:Mapped[str]=mapped_column(String(32),nullable=False,comment="对外订单号")
    user_id:Mapped[int]=mapped_column(BIGINT(unsigned=True),nullable=False)
    status:Mapped[str]=mapped_column(String(20),nullable=False,server_default="pending"
                                     ,comment="pending待支付/paid已支付/shipped已发货/finished已完成/canceled已取消")
    total_amount:Mapped[decimal.Decimal]=mapped_column(DECIMAL(10,2),nullable=False,comment="商品总额")
    discount_amount:Mapped[decimal.Decimal]=mapped_column(DECIMAL(10,2),nullable=False
                                                          ,server_default=text("0.00"),comment="优惠金额")
    freight_amount:Mapped[decimal.Decimal]=mapped_column(DECIMAL(10,2),nullable=False,server_default=text("0.00"),comment="运费")
    pay_amount:Mapped[decimal.Decimal]=mapped_column(DECIMAL(10,2),nullable=False,comment="实付=total-discount+freight")
    user_coupon_id:Mapped[int|None]=mapped_column(BIGINT(unsigned=True), comment="使用的用户优惠卷")
    address_snapshot:Mapped[dict[str,Any]]=mapped_column(JSON,nullable=False,comment="收货地址快照")
    remark:Mapped[str|None]=mapped_column(String(255))
    pay_channel:Mapped[str|None]=mapped_column(String(20),comment="支付渠道，模拟值")
    trade_no:Mapped[str|None]=mapped_column(String(64),comment="支付平台流水号")
    paid_at:Mapped[datetime|None]=mapped_column(DATETIME)
    shipped_at:Mapped[datetime|None]=mapped_column(DATETIME)
    finished_at:Mapped[datetime|None]=mapped_column(DATETIME)
    canceled_at:Mapped[datetime|None]=mapped_column(DATETIME)
    cancel_reason:Mapped[str|None]=mapped_column(String(100))
    version:Mapped[int]=mapped_column(INTEGER(unsigned=True),nullable=False,server_default=text("0"))

    @property
    def expires_at(self)->datetime|None:
        if self.status!="pending" or self.created_at is None:
            return None
        return self.created_at + timedelta(minutes=EXPIRY_MINUTES)

    # 修改任意一端都会同步另一端
    items:Mapped[list["OrderItem"]]=relationship(
        back_populates="order",
        order_by="OrderItem.id"
    )


class OrderItem(Base,PKMixin,TimestampMixin):
    __tablename__ = "order_items"

    __table_args__ = (
        ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name="fk_order_items_order",
            ondelete="CASCADE"
        ),
        Index("idx_order_items_order", "order_id"),
        Index("idx_order_items_product", "product_id")
    )

    order_id: Mapped[int] = mapped_column(BIGINT(unsigned=True),nullable=False,)
    product_id: Mapped[int] = mapped_column(BIGINT(unsigned=True),nullable=False,comment="仅追溯用，不做外键约束",)
    product_name: Mapped[str] = mapped_column(String(200),nullable=False,comment="★ 快照",)
    product_image: Mapped[str | None] = mapped_column(String(255),comment="★ 快照",)
    price: Mapped[decimal.Decimal] = mapped_column(DECIMAL(10, 2),nullable=False,comment="★ 快照：下单时单价",)
    quantity: Mapped[int] = mapped_column(INTEGER(unsigned=True),nullable=False,)
    subtotal: Mapped[decimal.Decimal] = mapped_column(DECIMAL(10, 2),nullable=False,comment="price * quantity",)

    order:Mapped["Order"]=relationship(back_populates="items")

























