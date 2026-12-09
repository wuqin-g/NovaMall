
from sqlalchemy import String, Index, ForeignKeyConstraint, Integer, text
from sqlalchemy.dialects.mysql import TINYINT, BIGINT
from sqlalchemy.orm import Mapped,mapped_column

from app.db.base import PKMixin, Base,TimestampMixin


# 商品分类
class Category(Base,PKMixin,TimestampMixin):
    __tablename__ = "categories"


    __table_args__ = (
        ForeignKeyConstraint(
            ["parent_id"],
            ["categories.id"],
            name="fk_categories_parent",
            ondelete="SET NULL"
        ),
        Index("idx_categories_parent","parent_id","sort_order")
    )


    parent_id:Mapped[int|None]=mapped_column(BIGINT(unsigned=True),comment="NULL表示顶级分类")
    name:Mapped[str]=mapped_column(String(50),nullable=False)
    icon:Mapped[str|None]=mapped_column(String(255))
    sort_order:Mapped[int]=mapped_column(Integer,nullable=False,default=0,server_default=text("0"),comment="越大越靠前")
    is_active:Mapped[int]=mapped_column(TINYINT,nullable=False,default=1,server_default=text("1"))




