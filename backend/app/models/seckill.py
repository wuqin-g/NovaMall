from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, text, ForeignKeyConstraint
from sqlalchemy.dialects.mysql import BIGINT,DECIMAL,INTEGER,TINYINT
from sqlalchemy.orm import Mapped,mapped_column,relationship

from app.db.base import Base,TimestampMixin
from app.models.product import Product



class SeckillActivity(Base,TimestampMixin):
    __tablename__ = "seckill_activities"
    __table_args__ = (
        Index("idx_seckill_time","status","start_at","end_at"),
        Index("idx_seckill_product","product_id"),
        ForeignKeyConstraint(
            ["product_id"],["products.id"],name="fk_seckill_product"
        ),
    )
    id:Mapped[int]=mapped_column(
        INTEGER(unsigned=True),primary_key=True,autoincrement=True
    )
    product_id:Mapped[int]=mapped_column(
        BIGINT(unsigned=True),nullable=False
    )
    seckill_price:Mapped[Decimal]=mapped_column(
        DECIMAL(10,2),nullable=False
    )
    total_stock:Mapped[int]=mapped_column(
        INTEGER(unsigned=True),nullable=False
    )
    sold_count:Mapped[int]=mapped_column(
        INTEGER(unsigned=True),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    per_user_limit:Mapped[int]=mapped_column(
        INTEGER(unsigned=True),
        nullable=False,
        default=1,
        server_default=text("1")
    )
    start_at:Mapped[datetime]=mapped_column(DateTime,nullable=False)
    end_at:Mapped[datetime]=mapped_column(DateTime,nullable=False)
    status:Mapped[int]=mapped_column(
        TINYINT,
        nullable=False,
        default=0,
        server_default=text("0")
    )
    product:Mapped[Product]=relationship()
