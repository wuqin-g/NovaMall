from typing import Literal

from fastapi import APIRouter, Query
from fastapi.params import Depends

from app.core.deps import DbSession, require_admin
from app.core.response import ApiResponse, PageData, paginate, success
from app.schemas.order import OrderOut
from app.services import order as order_service
OrderStatus=Literal[
    "pending",
    "paid",
    "shipped",
    "finished",
    "canceled"
]
router=APIRouter(
    prefix="/admin/orders",
    tags=["后台-订单"],
    dependencies=[Depends(require_admin)]
)
@router.get("",response_model=ApiResponse[PageData[OrderOut]])
async def list_orders(
        db:DbSession,
        page:int=Query(1,ge=1),
        size:int=Query(20,ge=1,le=100),
        status:OrderStatus|None=Query(None),
        order_no:str|None=Query(None,max_length=32),
        user_id:int|None=Query(None)
):
    items,total=await order_service.list_admin_orders(
        db,
        status=status,
        order_no=order_no,
        user_id=user_id,
        page=page,
        size=size,
    )
    return success(
        data=paginate(items,total,page,size)
    )

@router.put(
    "/{order_no}/ship",
    response_model=ApiResponse[OrderOut],
)
async def ship_order(
        order_no:str,
        db:DbSession,
):
    return success(
        data=await order_service.ship_admin_order(db,order_no),
        message="发货成功"
    )