from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4
from redis import RedisError

from app.core.logging import logger
from app.core.deps import DbSession
from app.core.exceptions import BizError, ErrorCode
from app.core.redis import coupon_lock_key, release_lock, acquire_lock
from app.models import User, UserCoupon
from app.schemas.coupon import AvailableCouponsOut, CouponCreateIn
from app.schemas.order import CouponOut, UserCouponOut
from app.crud import coupon as coupon_crud
from app.services.order import q2, calc_coupon_discount


async def list_coupons(
        db:DbSession,
        user:User|None,
)->list[CouponOut]:
    now=datetime.now(timezone.utc).replace(tzinfo=None)
    coupons=await coupon_crud.list_public(db,now)

    received_ids:set[int]=set()
    if user is not None:
        received_ids=await coupon_crud.get_received_ids(
            db,
            user.id,
            [c.id for c in coupons]
        )
    return [
        CouponOut.model_validate(c).model_copy(
            update={"received":c.id in received_ids}
        )
        for c in coupons
    ]


async def receive_coupon(
        db:DbSession,
        redis,
        user:User,
        coupon_id:int
)->UserCouponOut:

    # 按 coupon_id 生成锁名，并生成随机串用于防误删
    lock_key=coupon_lock_key(coupon_id)
    lock_value=await acquire_lock(redis,lock_key,ttl=5)

    # 抢锁失败直接快速返回 429，不进入后续耗时的数据库事务
    if lock_value is None:
        raise BizError(
            ErrorCode.TOO_MANY_REQUESTS,
            "操作太快，请稍后重试",
            http_status=429
        )
    try:
        # 根据coupon_id查询优惠券 并检查优惠券状态
        coupon=await coupon_crud.get_by_coupon_id(
            db,coupon_id,for_update=True
        )
        if coupon is None or coupon.is_active !=1:
            raise BizError(
                ErrorCode.COUPON_NOT_FOUND,
                "优惠券不存在或已停用",
                http_status=404,
            )
        now=datetime.now(timezone.utc).replace(tzinfo=None)
        if now<coupon.start_at or now >coupon.end_at:
            raise BizError(
                ErrorCode.COUPON_OUT_OF_DATE,
                "优惠券不在有效期内"
            )
        if coupon.received_count>= coupon.total_count:
            raise BizError(
                ErrorCode.COUPON_SOLD_OUT,
                "优惠券已领完"
            )
        count=await coupon_crud.count_received(
            db,user.id,coupon_id
        )
        if count>=coupon.per_user_limit:
            raise BizError(
                ErrorCode.COUPON_LIMIT_EXCEEDED,
                "已超过每人限领数量"
            )
        if not await coupon_crud.increment_received(db,coupon_id):
            raise BizError(
                ErrorCode.COUPON_SOLD_OUT,
                "优惠券已领完"
            )
        user_coupon=UserCoupon(
            user_id=user.id,
            coupon_id=coupon_id,
            status="unused",
            order_id=None,
            received_at=now,
            used_at=None,
            expired_at=coupon.end_at,
            coupon=coupon
        )
        db.add(user_coupon)

        await db.flush()
        await db.refresh(coupon,attribute_names=["received_count"])

        result=UserCouponOut.model_validate(user_coupon)
        await db.commit()
        return result
    except Exception:
        await db.rollback()
        raise
    finally:
        try:
            await release_lock(redis,lock_key,lock_value)
        except RedisError as exc:
            logger.warning(
                "释放优惠券锁失败 coupon_id={} err={}",
                coupon_id,
                exc,
            )



async def list_mine(
        db:DbSession,
        user:User,
        status:str|None=None
)->list[UserCouponOut]:
    if status is not None and status not in{
        "unused","used","expired"
    }:
        raise BizError(
            ErrorCode.VALIDATION,
            "status必须是unused、used或 expired",
        )
    now =datetime.now(timezone.utc).replace(tzinfo=None)
    rows=await coupon_crud.list_mine(
        db,user.id,now,status
    )
    result=[]
    for row in rows:
        item=UserCouponOut.model_validate(row)
        if row.status=="unused"and row.expired_at<=now:
            item=item.modle_copy(update={"status":"expired"})
        result.append(item)

    return result



async def list_available(
        db:DbSession,
        user:User,
        amount:Decimal
)->AvailableCouponsOut:
    amount=q2(amount)
    now =datetime.now(timezone.utc).replace(tzinfo=None)
    rows=await coupon_crud.list_available(
        db,user.id,amount,now
    )

    scored=[
        (calc_coupon_discount(row.coupon,amount),row)
        for row in rows
    ]
    scored.sort(key=lambda entry:entry[0],reverse=True)

    return AvailableCouponsOut(
        amount=amount,
        coupons=[
            UserCouponOut.model_validate(row)
            for _,row in scored
        ],
        best_coupon_id=scored[0][1].id if scored else None
    )

async def list_admin_coupons(
        db:DbSession
)->list[CouponOut]:
    rows=await coupon_crud.list_all(db)
    return  [
        CouponOut.model_validate(row).model_copy(
            update={"received":False}
        )
        for row in rows
    ]

async def create_coupon(
        db:DbSession,
        data:CouponCreateIn,
)->CouponOut:
    if data.end_at<=data.start_at:
        raise BizError(
            ErrorCode.VALIDATION,
            "结束时间必须晚于开始时间"
        )
    if data.per_user_limit>data.total_count:
        raise BizError(
            ErrorCode.VALIDATION,
            "每人限领数不能超过发行总量"
        )
    values=data.model_dump()

    if data.type=="full_reduction":
        if data.amount is None or data.amount<=0:
            raise BizError(
                ErrorCode.VALIDATION,
                "满减券必须提供大于0的amount",
            )
        if data.amount>=data.threshold:
            raise BizError(
                ErrorCode.VALIDATION,
                "满减金额必须小于使用门槛",
            )
        values["discount"]=None
        values["max_discount"]=None
    else:
        if(
            data.discount is None
            or not Decimal("0")<data.discount<Decimal("1")
        ):
            raise BizError(
                ErrorCode.VALIDATION,
                "折扣率必须在0和1只间"
            )
        discount=q2(data.discount)
        if not Decimal("0")<discount<Decimal("1"):
            raise BizError(
                ErrorCode.VALIDATION,
                "折扣率保留两位小数后必须在0和1只间"
            )
        values["discount"]=discount
        values["amount"]=None

    try:
        coupon=await coupon_crud.create(db,values)
        result=CouponOut.model_validate(coupon).model_copy(
            update={"received":False}
        )
        await db.commit()
        return result
    except Exception:
        await db.rollback()
        raise