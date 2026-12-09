from sqlalchemy import JSON,Index,String,UniqueConstraint,text
from sqlalchemy.dialects.mysql import BIGINT,TINYINT
from sqlalchemy.orm import Mapped,mapped_column

from app.db.base import Base,PKMixin,TimestampMixin




class Review(Base,PKMixin,TimestampMixin):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint(
            "order_id",
            "product_id",
            name="uk_reviews_order_product"
        ),
        Index("idx_reviews_product","product_id","created_at"),
        Index("idx_reviews_user","user_id","created_at")
    )
    user_id:Mapped[int]=mapped_column(
        BIGINT(unsigned=True),nullable=False
    )
    product_id:Mapped[int]=mapped_column(
        BIGINT(unsigned=True),nullable=False
    )
    order_id:Mapped[int]=mapped_column(
        BIGINT(unsigned=True),nullable=False
    )
    rating:Mapped[int]=mapped_column(
        TINYINT(unsigned=True),nullable=False
    )
    content:Mapped[str|None]=mapped_column(String(1000))
    images:Mapped[list[str]|None]=mapped_column(JSON)
    is_anonymous:Mapped[int]=mapped_column(
        TINYINT,
        nullable=False,
        default=0,
        server_default=text("0")
    )