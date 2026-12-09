from datetime import datetime,timezone
from itertools import product
from math import remainder
from zipfile import is_zipfile

from app.core.deps import DbSession
from app.core.exceptions import BizError, ErrorCode
from app.core.queue import enqueue_seckill_order
from app.core.redis import seckill_stock_key, check_seckill_rate_limit
from app.models import User
from app.schemas.product import ProductOut
from app.schemas.seckill import SeckillActivityOut, SeckillDetailOut, SeckillOrderIn, SeckillOrderOut
from app.crud import seckill as seckill_crud

async def list_activities(
        db:DbSession,
        *,
        status:int|None=None,
)->list[SeckillActivityOut]:
    now =datetime.now(timezone.utc).replace(tzinfo=None)
    rows=await seckill_crud.list_activities(db,now=now,status=status)

    return [
        SeckillActivityOut(
            id=activity.id,
            product_id=activity.product_id,
            seckill_price=activity.seckill_price,
            total_stock=activity.total_stock,
            sold_count=activity.sold_count,
            per_user_limit=activity.per_user_limit,
            start_at=activity.start_at,
            end_at=activity.end_at,
            status=state,
            remaining_stock=activity.total_stock-activity.sold_count,
            product=(
                ProductOut.model_validate(activity.product)
                if activity.product is not None
                else None
            ),
        )for activity,state in rows
    ]

async def get_detail(
        db:DbSession,
        redis,
        activity_id:int,
)->SeckillDetailOut:
    activity=await seckill_crud.get_by_id(db,activity_id)
    if activity is None:
        raise BizError(
            ErrorCode.SECKILL_NOT_FOUND,
            "秒杀活动不存在",
            http_status=404
        )
    server_time=datetime.now(timezone.utc)
    now=server_time.replace(tzinfo=None)

    if now<activity.start_at:
        status=0
    elif now>activity.end_at:
        status=2
    else:
        status=1

    raw=await redis.get(seckill_stock_key(activity_id))

    if raw is None:
        remaining_stock=activity.total_stock if status==0 else 0
    else:
        remaining_stock=int(raw)

    return SeckillDetailOut(
        id=activity.id,
        product_id=activity.product_id,
        seckill_price=activity.seckill_price,
        total_stock=activity.total_stock,
        sold_count=activity.sold_count,
        per_user_limit=activity.per_user_limit,
        start_at=activity.start_at,
        end_at=activity.end_at,
        status=status,
        remaining_stock=remaining_stock,
        product=(
            ProductOut.model_validate(activity.product)
            if activity.product is not None
            else None
        ),
        server_time=server_time
    )

async def order_activity(
        db:DbSession,
        redis,
        arq_pool,
        user:User,
        activity_id:int,
        data:SeckillOrderIn,
)->SeckillOrderOut:
    activity= await seckill_crud.get_by_id(db,activity_id)
    if activity is None:
        raise BizError(
            ErrorCode.SECKILL_NOT_FOUND,
            "秒杀活动不存在",
            http_status=404
        )

    now=datetime.now(timezone.utc).replace(tzinfo=None)

    if now < activity.start_at:
        raise BizError(
            ErrorCode.SECKILL_NOT_STARTED,
            "秒杀尚未开始",
        )
    if now >activity.end_at:
        raise BizError(
            ErrorCode.SECKILL_ENDED,
            "秒杀已结束"
        )
    product=activity.product

    if product is None or product.is_deleted==1:
        raise BizError(
            ErrorCode.PRODUCT_NOT_FOUND,
            "商品不存在",
            http_status=404
        )
    if product.status!=1:
        raise BizError(
            ErrorCode.PRODUCT_OFF_SHELF,
            "商品已下架",
        )
    if data.quantity>activity.per_user_limit:
        raise BizError(
            ErrorCode.VALIDATION,
            "超过秒杀限购数量",
        )
    address=await seckill_crud.get_order_address(db,user.id)
    if address is None:
        raise BizError(
            ErrorCode.ADDRESS_NOT_FOUND,
            "请先添加收货地址",
        )
    await check_seckill_rate_limit(redis,user.id)

    result=await enqueue_seckill_order(
        arq_pool,
        activity_id,
        user.id,
        product_id=activity.product_id,
        seckill_price=str(activity.seckill_price),
        address_snapshot={
            "receiver_name":address.receiver_name,
            "receiver_phone":address.receiver_phone,
            "province":address.province,
            "city":address.city,
            "district":address.district,
            "detail":address.detail,
        },
    )
    if result==-1:
        raise BizError(
            ErrorCode.SECKILL_ALREADY_JOINED,
            "您已参与过该秒杀",
        )
    if result==0:
        raise BizError(
            ErrorCode.SECKILL_SOLD_OUT,
            "已售罄",
        )
    return SeckillOrderOut(activity_id=activity_id)





