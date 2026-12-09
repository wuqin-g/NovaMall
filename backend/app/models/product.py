import decimal
from sqlalchemy import Index, ForeignKeyConstraint, String, Text, text
from sqlalchemy.dialects.mysql import BIGINT, DECIMAL, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PKMixin, TimestampMixin


# 商品
class Product(Base,PKMixin,TimestampMixin):
    __tablename__ = "products"

    __table_args__ = (
        # 索引
        Index("idx_products_category","category_id","status","is_deleted"),
        Index("idx_products_hot","status","is_deleted","sales"),
        Index("idx_products_price","price"),
        Index("idx_products_name","name",mysql_length=50),
        # 外键
        ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name="fk_products_category"
        )
    )

    category_id:Mapped[int]=mapped_column(BIGINT(unsigned=True),nullable=False)
    name:Mapped[str]=mapped_column(String(200),nullable=False)
    subtitle:Mapped[str|None]=mapped_column(String(255),comment="副标题/卖点")
    description:Mapped[str|None]=mapped_column(Text,comment="详情，富文本或Markdown")
    main_image:Mapped[str|None]=mapped_column(String(255),comment="主图")
    price:Mapped[decimal.Decimal]=mapped_column(DECIMAL(10,2),nullable=False,comment="现价")
    original_price:Mapped[decimal.Decimal|None]=mapped_column(DECIMAL(10,2),comment="划线价，仅展示")
    stock:Mapped[int]=mapped_column(INTEGER(unsigned=True),nullable=False,default=0,server_default=text("0"),comment="库存")
    sales:Mapped[int]=mapped_column(INTEGER(unsigned=True),nullable=False,default=0,server_default=text("0"),comment="销量")
    unit:Mapped[str]=mapped_column(String(20),nullable=False,default="件",server_default="件")
    status:Mapped[int]=mapped_column(TINYINT,nullable=False,default=1,server_default=text("1"),comment="1上架0下架")
    is_deleted:Mapped[int]=mapped_column(TINYINT,nullable=False,default=0,server_default=text("0"),comment="1已删除")
    version:Mapped[int]=mapped_column(INTEGER(unsigned=True),default=0,server_default=text("0"),comment="乐观锁版本号")
    # back_populates="product"：与 ProductImage.product 建立双向绑定，
    # 修改任意一端都会同步另一端。
    images: Mapped[list["ProductImage"]] = relationship(
        back_populates="product",
        order_by="ProductImage.sort_order",
    )

# 商品图片
class ProductImage(Base,PKMixin,TimestampMixin):
    __tablename__ = "product_images"

    __table_args__ = (
        Index("idx_product_images_product","product_id","sort_order"),
        ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_product_images_product",
            ondelete="CASCADE"
        )
    )

    product_id:Mapped[int]=mapped_column(BIGINT(unsigned=True),nullable=False)
    url:Mapped[str]=mapped_column(String(255),nullable=False)
    sort_order:Mapped[int]=mapped_column(INTEGER,default=0,server_default=text("0"),nullable=False)
    product: Mapped["Product"] = relationship(back_populates="images")




