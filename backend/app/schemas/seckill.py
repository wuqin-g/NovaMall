from decimal import Decimal

from typing import Literal
from pydantic import BaseModel, field_serializer, Field

from app.schemas.common import UtcDateTime
from app.schemas.product import ProductOut


class SeckillActivityOut(BaseModel):
    id:int
    product_id:int
    seckill_price:Decimal
    total_stock:int
    sold_count:int
    per_user_limit:int
    start_at:UtcDateTime
    end_at:UtcDateTime
    status:Literal[0,1,2]
    remaining_stock:int
    product:ProductOut|None

    @field_serializer("seckill_price")
    def serialize_seckill_price(self,value:Decimal)->str:
        return f"{value:.2f}"

class SeckillDetailOut(SeckillActivityOut):
    server_time:UtcDateTime




class SeckillOrderIn(BaseModel):
    quantity:int=Field(default=1,ge=1,le=1,strict=True)

class SeckillOrderOut(BaseModel):
    activity_id:int
    status:Literal["queued"]="queued"
    message:str="抢购成功，订单正在生成中"
    order_no:None=None
