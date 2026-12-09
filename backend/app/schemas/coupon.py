from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.order import UserCouponOut


class CouponCreateIn(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    type:Literal["full_reduction","discount"]
    threshold:Decimal=Field(
        ge=0,max_digits=10,decimal_places=2
    )
    amount:Decimal|None=Field(
        default=None,allow_inf_nan=False
    )
    discount:Decimal|None=Field(
        default=None,allow_inf_nan=False
    )
    max_discount:Decimal|None=Field(
        default=None,gt=0,max_digits=10,decimal_places=2
    )
    total_count:int=Field(gt=0,le=4294967295)
    per_user_limit:int=Field(
        default=1,ge=1,le=4294967295
    )
    start_at:datetime
    end_at:datetime
    is_active:Literal[0,1]=1

    @field_validator("threshold","amount","max_discount")
    @classmethod
    def normalize_money(
            cls,value:Decimal|None
    )->Decimal|None:
        if value is None:
            return None
        return value.quantize(
            Decimal("0.01"),rounding=ROUND_HALF_UP
        )
    @field_validator("start_at","end_at")
    @classmethod
    def normalize_time(cls,value:datetime)->datetime:
        if value.tzinfo is not None:
            value=value.astimezone(timezone.utc)
        return value.replace(tzinfo=None,microsecond=0)


class AvailableCouponsOut(BaseModel):
    amount:Decimal
    coupons:list[UserCouponOut]
    best_coupon_id:int|None