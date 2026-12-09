from decimal import Decimal
from pydantic import BaseModel, Field
from app.schemas.product import ProductOut

class CartAddIn(BaseModel):
    product_id:int =Field(ge=1)
    quantity:int = Field(default=1,ge=1,le=99)


class CartUpdateIn(BaseModel):
    quantity:int|None=None
    selected:bool|None=None


class CartSelectAllIn(BaseModel):
    selected:bool


class CartItemOut(BaseModel):
    product_id:int
    quantity:int                    # 数量
    selected:bool                   # 是否被选中结算
    added_at:str                    # 添加时间
    product:ProductOut|None=None    # 商品详情信息
    invalid:bool                    # 是否已失效
    invalid_reason:str|None=None    # 失效原因



class CartSummaryOut(BaseModel):
    items:list[CartItemOut]     # 购物车中的商品明细列表
    count:int                   # 购物车商品总数量
    selected_count:int          # 已选中的商品数量
    total_amount:Decimal        # 商品总金额
    pay_amount:Decimal          # 应付金额






