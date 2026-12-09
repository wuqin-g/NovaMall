from asyncio import timeout
from typing import Literal

from fastapi import APIRouter, Query, Body
from redis import RedisError

from app.core.deps import DbSession, RedisDep, CurrentUser
from app.core.exceptions import BizError, ErrorCode
from app.core.redis import rate_limit_key, check_minute_rate_limit
from app.core.response import success, paginate
from app.schemas.order import OrderPreviewIn, CreateOrderIn, PayOrderIn, CancelOrderIn
from app.services import order as order_service

router=APIRouter(prefix="/orders",tags=["订单"])

OrderStatus=Literal["pending","paid","shipped","finished","canceled"]

@router.post("/preview")
async def preview_orders(
        data:OrderPreviewIn,db:DbSession,redis:RedisDep,user:CurrentUser
):
    return success(data=await order_service.preview(db,redis,user,data))

@router.post("",status_code=201)
async def create_order(
        data:CreateOrderIn,
        db:DbSession,
        redis:RedisDep,
        user:CurrentUser
):
    key=rate_limit_key("api",f"{user.id}:/api/v1/orders")

    try:
        async with timeout(2.0):
            await check_minute_rate_limit(redis,key,limit=10)
    except(RedisError,TimeoutError) as exc:
        raise BizError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "下单暂不可用，请稍后重试",
            http_status=503,
        )from exc
    return success(
        message="下单成功",
        data=await order_service.create_order(db,redis,user,data)
    )


@router.get("")
async def get_order(db:DbSession,
                    user:CurrentUser,
                    page:int=Query(1,ge=1),
                    size:int=Query(10,ge=1,le=50),
                    status:OrderStatus|None=Query(None)
                    ):
    items,total=await order_service.list_orders(
        db,user,status=status,page=page,size=size
    )
    return success(data=paginate(items,total,page,size))


@router.get("/{order_no}")
async def get_order_detail(db:DbSession,order_no:str,user:CurrentUser):
    return success(data=await order_service.get_order_detail(db,user,order_no))


@router.post("/{order_no}/pay")
async def pay_order(
        order_no:str,
        db:DbSession,
        user:CurrentUser,
        data:PayOrderIn|None=Body(default=None)
):
    pay_channel=data.pay_channel if data is not None else "mock"
    return success(
        message="支付成功",
        data=await order_service.pay_order(
            db,
            user,
            order_no,
            pay_channel
        )
    )

@router.post("/{order_no}/cancel")
async def cancel_order(
        order_no:str,
        db:DbSession,
        user:CurrentUser,
        data:CancelOrderIn|None=Body(default=None)
):
    reason=data.reason if data is not None else None

    return success(
        message="订单已取消",
        data=await order_service.cancel_order(
            db,
            user,
            order_no,
            reason
        )
    )

@router.post("/{order_no}/confirm")
async def confirm_order(
        order_no:str,
        db:DbSession,
        user:CurrentUser
):
    return success(
        message="已确认收货",
        data=await order_service.confirm_order(db,user,order_no)
    )


