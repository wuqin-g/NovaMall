from datetime import datetime
from decimal import Decimal

from sqlalchemy import select, update, or_, and_
from sqlalchemy.orm import selectinload, contains_eager

from app.core.deps import DbSession
from app.models.coupon import UserCoupon, Coupon


# 某用户手上所有未使用的卷
async def list_for_user(db:DbSession,user_id:int)->list[UserCoupon]:
    stmt=(
        select(UserCoupon)
        .options(selectinload(UserCoupon.coupon))
        .where(UserCoupon.user_id==user_id,UserCoupon.status=="unused")
    )
    return list((await db.execute(stmt)).scalars().all())


async def get_owned(db:DbSession,user_coupon_id:int,user_id:int,*,for_update:bool=False)->UserCoupon|None:
    """获取属于当前用户的指定优惠券"""
    stmt = (
        select(UserCoupon)
        .options(selectinload(UserCoupon.coupon))
        .where(UserCoupon.id == user_coupon_id, UserCoupon.user_id == user_id)
    )
    if for_update:
        stmt=stmt.with_for_update().execution_options(populate_existing=True)
    return (await db.execute(stmt)).scalar_one_or_none()


async def list_public(
        db:DbSession,
        now:datetime
)->list[Coupon]:
    stmt=(
        select(Coupon)
        .where(
            Coupon.is_active==1,
            Coupon.end_at>now,
        )
        .order_by(Coupon.end_at.asc(),Coupon.id.asc())
    )
    return list((await db.execute(stmt)).scalars().all())

async def get_received_ids(
        db:DbSession,
        user_id:int,
        coupon_ids:list[int]
)->set[int]:
    if not coupon_ids:
        return set()
    stmt=select(UserCoupon.coupon_id).where(
        UserCoupon.user_id==user_id,
        UserCoupon.coupon_id.in_(coupon_ids)
    )
    return set((await db.execute(stmt)).scalars().all())

async def get_by_coupon_id(
        db:DbSession,
        coupon_id:int,
        *,
        for_update:bool=False,
)->Coupon|None:
    stmt=(
        select(Coupon)
        .where(Coupon.id==coupon_id)
    )
    if for_update:
        stmt=stmt.with_for_update().execution_options(populate_existing=True)
    return (await db.execute(stmt)).scalar_one_or_none()

async def count_received(
        db:DbSession,
        user_id:int,
        coupon_id:int,
)->int:
    # 锁定读跳过认证查询建立的旧快照
    stmt=(
        select(UserCoupon.id)
        .where(
            UserCoupon.user_id==user_id,
            UserCoupon.coupon_id==coupon_id
        )
        .with_for_update()    # 加锁查询（当前读）
    )
    return len((await db.execute(stmt)).scalars().all())

async def increment_received(db:DbSession,coupon_id:int)->bool:
    stmt=(
        update(Coupon)
        .where(
            Coupon.id==coupon_id,
            Coupon.received_count<Coupon.total_count,
        )
        .values(received_count=Coupon.received_count+1)
        .execution_options(synchronize_session=False)
    )
    result=await db.execute(stmt)
    return result.rowcount==1


async def list_mine(
        db:DbSession,
        user_id:int,
        now:datetime,
        status:str|None,
)->list[UserCoupon]:
    stmt=(
        select(UserCoupon)
        .join(UserCoupon.coupon)
        .options(contains_eager(UserCoupon.coupon))
        .where(UserCoupon.user_id==user_id)
    )
    if status=="unused":
        stmt=stmt.where(
            UserCoupon.status=="unused",
            UserCoupon.expired_at>now
        )
    elif status=="used":
        stmt=stmt.where(UserCoupon.status=="used")
    elif status=="expired":
        stmt=stmt.where(
            or_(
                UserCoupon.status=="expired",
                and_(
                    UserCoupon.status=="unused",
                    UserCoupon.expired_at<=now,
                ),
            )
        )
    stmt= stmt.order_by(
        UserCoupon.received_at.desc(),
        UserCoupon.id.desc(),
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_available(
        db:DbSession,
        user_id:int,
        amount:Decimal,
        now:datetime
)->list[UserCoupon]:
    stmt=(
        select(UserCoupon)
        .join(UserCoupon.coupon)
        .options(contains_eager(UserCoupon.coupon))
        .where(
            UserCoupon.user_id==user_id,
            UserCoupon.status=="unused",
            UserCoupon.expired_at>now,
            Coupon.is_active==1,
            Coupon.start_at<=now,
            Coupon.end_at>=now,
            Coupon.threshold<=amount
        )
        .order_by(UserCoupon.id.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_all(db:DbSession)->list[Coupon]:
    stmt=select(Coupon).order_by(Coupon.id.desc())
    return list((await db.execute(stmt)).scalars().all())

async def create(db:DbSession,values:dict)->Coupon:
    coupon=Coupon(**values,received_count=0)
    db.add(coupon)
    await db.flush()
    return coupon

