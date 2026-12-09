from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import DbSession, OptionalUser, CurrentUser, RedisDep
from app.core.response import success
from app.models import UserCoupon
from app.services import coupon as coupon_service

router=APIRouter(prefix="/coupons",tags=["优惠券"])

@router.get("")
async def get_coupons(
        db:DbSession,
        user:OptionalUser,
):
    return success(
        data=await coupon_service.list_coupons(db,user)
    )

@router.get("/mine")
async def get_my_coupons(
        db:DbSession,
        user:CurrentUser,
        status:str|None=None,
):
    return success(
        data=await coupon_service.list_mine(db,user,status)
    )

@router.get("/available")
async def get_available_coupons(
        db:DbSession,
        user:CurrentUser,
        amount:Annotated[
            Decimal,
            Query(ge=0,max_digits=10,decimal_places=2)
        ]
):
    return success(
        data=await coupon_service.list_available(db,user,amount)
    )



@router.post("/{coupon_id}/receive",status_code=201)
async def receive_coupon(
        db:DbSession,
        redis:RedisDep,
        user:CurrentUser,
        coupon_id:int
):
    return success(
        data=await coupon_service.receive_coupon(
            db,redis,user,coupon_id
        ),
          message="领取成功"
    )



