from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

# 返回分类
class CategoryOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)

    id:int
    name:str
    icon:str|None=None
    sort_order:int
    children:list["CategoryOut"]=[]

# 返回商品
class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    subtitle: str | None = None
    main_image: str | None = None
    price: Decimal
    original_price: Decimal | None = None
    stock: int
    sales: int
    category_id: int
    status: int


# 返回商品详情
class ProductDetailOut(ProductOut):
    description: str | None = None
    unit: str
    category_name: str
    images: list[str]
    created_at: datetime