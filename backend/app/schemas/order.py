
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from app.schemas.common import UtcDateTime

# 卷模板
class CouponOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:int
    name:str
    type:str
    threshold:Decimal
    amount:Decimal|None=None
    discount:Decimal|None=None
    max_discount:Decimal|None=None
    total_count:int
    received_count:int
    per_user_limit:int
    start_at:UtcDateTime
    end_at:UtcDateTime
    is_active:int
    # 当前用户是否已领取。
    received:bool=True

# 用户持有的卷
class UserCouponOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:int
    coupon_id:int
    status:str
    order_id:int|None=None
    received_at:UtcDateTime
    used_at:UtcDateTime|None=None
    expired_at:UtcDateTime
    coupon:CouponOut


# 订单明细
class OrderItemOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)

    id:int
    product_id:int
    product_name:str
    product_image:str|None=None
    price:Decimal
    quantity:int
    subtotal:Decimal


# 结算预览请求
class OrderPreviewIn(BaseModel):
    address_id:int
    cart_item_ids:list[int]
    coupon_id:int|None=None
    remark:str|None=Field(default=None,max_length=255)


# 结算预览响应
class OrderPreviewOut(BaseModel):
    items:list[OrderItemOut]
    total_amount:Decimal
    discount_amount:Decimal
    freight_amount:Decimal
    pay_amount:Decimal
    coupon_id:int|None=None
    available_coupons:list[UserCouponOut]
    best_coupon_id:int|None=None

# 地址快照
class AddressSnapshotOut(BaseModel):
    receiver_name:str
    receiver_phone:str
    province:str
    city:str
    district:str
    detail:str

# 下单请求=结算预览请求
class CreateOrderIn(OrderPreviewIn):
    pass

# 完整订单对象
class OrderOut(BaseModel):
    id:int
    order_no:str
    status:str
    user_id:int
    username:str
    total_amount:Decimal
    discount_amount:Decimal
    freight_amount:Decimal
    pay_amount:Decimal
    remark:str|None=None
    address_snapshot:AddressSnapshotOut
    items:list[OrderItemOut]
    paid_at:UtcDateTime|None=None
    shipped_at:UtcDateTime|None=None
    finished_at:UtcDateTime|None=None
    canceled_at:UtcDateTime|None=None
    cancel_reason:str|None=None
    created_at:UtcDateTime
    expires_at:UtcDateTime|None=None

class PayOrderIn(BaseModel):
    pay_channel:Literal["mock","alipay","wechat"]="mock"

class CancelOrderIn(BaseModel):
    reason:str|None=Field(default=None,max_length=100)


