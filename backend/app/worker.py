from datetime import datetime, timezone,timedelta
from decimal import Decimal

from arq import Retry, cron

from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import BizError,ErrorCode
from app.core.logging import logger
from app.core.queue import get_arq_redis_settings
from app.core.redis import refund_seckill_stock,seckill_stock_key
from app.db.session import AsyncSessionLocal,engine
from app.models import Order,OrderItem,Product,SeckillActivity
from app.models.order import EXPIRY_MINUTES
from app.services.order import calc_freight
from app.crud import order as order_crud
from app.services import order as order_service



async def release_if_uncommitted(
        redis,
        activity_id:int,
        user_id:int,
        order_no:str,
):
    async with AsyncSessionLocal() as db:
        async with db.begin():
            await db.get(
                SeckillActivity,
                activity_id,
                with_for_update=True,
            )

            existing=(
                await db.execute(
                    select(Order.order_no)
                    .where(Order.order_no==order_no)
                )
            ).scalar_one_or_none()

            if existing is not None:
                return existing

            await refund_seckill_stock(redis,activity_id,user_id)

    return None

async def create_seckill_order(
        ctx,
        *,
        activity_id:int,
        user_id:int,
        product_id:int,
        seckill_price:str,
        address_snapshot:dict
):
    order_no=f"SK{activity_id:X}U{user_id:X}"

    try:
        async with AsyncSessionLocal() as db:
            async with db.begin():
                activity =await db.get(
                    SeckillActivity,
                    activity_id,
                    with_for_update=True,
                )

                existing=(
                    await db.execute(
                        select(Order.order_no)
                        .where(Order.order_no==order_no)
                    )
                ).scalar_one_or_none()

                if existing is not None:
                    return existing

                if activity is None:
                    raise BizError(
                        ErrorCode.SECKILL_NOT_FOUND,
                        "秒杀活动不存在",
                    )
                if activity.sold_count>=activity.total_stock:
                    raise BizError(
                        ErrorCode.SECKILL_SOLD_OUT,
                        "秒杀库存不足",
                    )

                product=await db.get(
                    Product,
                    product_id,
                    with_for_update=True
                )
                if product is None or product.is_deleted==1:
                    raise BizError(
                        ErrorCode.PRODUCT_NOT_FOUND,
                        "商品不存在",
                    )
                if product.status!=1:
                    raise BizError(
                        ErrorCode.PRODUCT_OFF_SHELF,
                        "商品已下架",
                    )
                if product.stock <1:
                    raise BizError(
                        ErrorCode.STOCK_NOT_ENOUGH,
                        "商品库存不足",
                    )
                price=Decimal(seckill_price)
                freight=calc_freight(price)

                order=Order(
                    order_no=order_no,
                    user_id=user_id,
                    status="pending",
                    total_amount=price,
                    discount_amount=Decimal("0.00"),
                    freight_amount=freight,
                    pay_amount=price+freight,
                    address_snapshot=address_snapshot,
                )
                db.add(order)
                await db.flush()

                db.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=product_id,
                        product_name=product.name,
                        product_image=product.main_image,
                        price=price,
                        quantity=1,
                        subtotal=price,
                    )
                )
                product.stock -=1
                product.sales +=1
                activity.sold_count +=1
        return order_no
    except BizError as exc:
        logger.warning(
            "秒杀建单失败 order_no={} code={} message={}",
            order_no,
            exc.code,
            exc.message
        )
    except (SQLAlchemyError,RedisError):
        logger.exception("秒杀建单异常 order_no={}",order_no)

        if ctx["job_try"]<5:
            raise Retry(defer=5)

    try:
        return await release_if_uncommitted(
            ctx["redis"],
            activity_id,
            user_id,
            order_no,
        )
    except (SQLAlchemyError,RedisError):
        logger.exception(
            "无法确认提交结果，保留秒杀名额等待重试 order_no={}",
            order_no,
        )
        raise Retry(defer=5)

async def cancel_expired_orders(ctx)->int:
    now =datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff= now - timedelta(minutes=EXPIRY_MINUTES)

    try:
        async with AsyncSessionLocal() as db:
            order_nos= await order_crud.list_expired_order_nos(
                db,
                cutoff=cutoff
            )
        canceled=0
        for order_no in order_nos:
            async with AsyncSessionLocal() as db:
                async with db.begin():
                    changed =await order_service.cancel_expired_order(
                        db,
                        order_no,
                        cutoff=cutoff,
                        now=now
                    )
            if changed:
                canceled +=1
                logger.info(
                    "超时订单已取消 order_no={}",
                    order_no,
                )
        logger.info(
            "超时订单扫描结束 candidates={} canceled={}",
            len(order_nos),
            canceled
        )

        return canceled
    except SQLAlchemyError as exc:
        logger.exception("超时订单扫描或取消失败")
        raise Retry(defer=5) from exc



RECONCILE_SECKILL_STOCK_LUA="""
local other_jobs = redis.call("ZCARD",KEYS[2])
if redis.call("ZSCORE",KEYS[2],ARGV[1]) then
    other_jobs=other_jobs-1
end
if other_jobs>0 then
    return {-1,""}
end

local raw =redis.call("GET",KEYS[1])
if raw == ARGV[2] then
    return {0,raw}
end
redis.call("SET",KEYS[1],ARGV[2],"KEEPTTL")
return {1,raw or "(missing)"}
"""

async def reconcile_seckill_stock(ctx)->int:
    redis=ctx["redis"]
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(minutes=5)
    repaired=0

    try:
        async with AsyncSessionLocal() as db:
            ids=(await  db.scalars(
                select(SeckillActivity.id).where(SeckillActivity.end_at<=cutoff)
            )).all()

        for activity_id in ids:
            async with AsyncSessionLocal() as db:
                async with db.begin():
                    activity =await db.get(
                        SeckillActivity,activity_id,with_for_update=True
                    )
                    if activity is None or activity.end_at>cutoff:
                        continue

                    expected=activity.total_stock-activity.sold_count
                    if expected<0:
                        logger.error(
                            "秒杀库存账本异常 activity={} expected={}",
                            activity_id,expected
                        )
                        continue

                    status,previous=await redis.eval(
                        RECONCILE_SECKILL_STOCK_LUA,
                        2,
                        seckill_stock_key(activity_id),
                        redis.default_queue_name,
                        ctx["job_id"],
                        expected,
                    )
                    if status ==-1:
                        logger.info("秒杀库存对帐推迟：队列还有其他任务")
                        break
                    if status ==0:
                        logger.info(
                            "秒杀库存对账一致，activity={} stock={}",
                            activity_id,expected,
                        )
                        continue

                    repaired +=1
                    logger.warning(
                        "秒杀库存对账不一致，已修正activity={} redis_before={} mysql={}",
                        activity_id,previous,expected
                    )
    except (SQLAlchemyError,RedisError) as exc:
        logger.exception("秒杀库存对账失败")
        raise Retry(defer=5) from exc

    return repaired



PREWARM_SECKILL_STOCK_LUA="""
local now =redis.call("TIME")
if tonumber(now[1])>=tonumber(ARGV[1]) then
    return 0
end
if redis.call("SET",KEYS[1],ARGV[2],"NX") then
    return 1
end 
return 0
"""

async def prewarm_seckill_stock(ctx)->int:
    redis=ctx["redis"]
    now =datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff= now+timedelta(minutes=5)
    warmed=0

    try:
        async with AsyncSessionLocal()as db:
            rows=(
                await db.execute(
                    select(
                        SeckillActivity.id,
                        SeckillActivity.start_at,
                        SeckillActivity.total_stock,
                        SeckillActivity.sold_count,
                    ).where(
                        SeckillActivity.start_at>now,
                        SeckillActivity.start_at<=cutoff
                    )
                )).all()

        for activity_id,start_at,total_stock,sold_count in rows:
            remaining=total_stock-sold_count
            if remaining<0:
                logger.error(
                    "秒杀库存账本异常 activity={} remaining={}",
                    activity_id,remaining
                )
                continue

            start_timestamp=int(start_at.replace(tzinfo=timezone.utc).timestamp())
            created=await redis.eval(
                PREWARM_SECKILL_STOCK_LUA,
                1,
                seckill_stock_key(activity_id),
                start_timestamp,
                remaining
            )

            if created ==1:
                warmed +=1
                logger.info(
                    "秒杀库存预热完成 activity={} stock={}",
                    activity_id,remaining,
                )
    except (SQLAlchemyError,RedisError)as exc:
        logger.exception("秒杀库存预热失败")
        raise Retry(defer=5) from exc

    return warmed


async def send_verification_email(ctx,user_id:int)->None:
    logger.info("模拟发送验证邮件 user_id={}",user_id)


async def shutdown(ctx):
    await engine.dispose()


class WorkerSettings:
    functions=[
        create_seckill_order,
        cancel_expired_orders,
        send_verification_email,
    ]
    cron_jobs=[
        cron(
            cancel_expired_orders,
            second=7,
            run_at_startup=True,
            max_tries=20
        ),
        cron(
            reconcile_seckill_stock,
            minute=5,
            second=30,
            max_tries=3,
        ),
        cron(
            prewarm_seckill_stock,
            second=20,
            run_at_startup=True,
            max_tries=3
        )
    ]
    redis_settings=get_arq_redis_settings()
    on_shutdown=shutdown
    max_tries=20
    job_timeout=30
    keep_result=3600

