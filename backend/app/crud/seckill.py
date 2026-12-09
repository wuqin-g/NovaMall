from datetime import datetime

from sqlalchemy import case, select
from sqlalchemy.orm import contains_eager

from app.core.deps import DbSession
from app.models import SeckillActivity, UserAddress


async def list_activities(
        db:DbSession,
        *,
        now:datetime,
        status:int|None
)->list[tuple[SeckillActivity,int]]:
    current_status=case(
        (SeckillActivity.start_at>now,0),
        (SeckillActivity.end_at<now,2),
        else_=1
    )
    stmt =(
        select(SeckillActivity,current_status.label("current_status"))
        .outerjoin(SeckillActivity.product)
        .options(contains_eager(SeckillActivity.product))
    )

    if status is not None:
        stmt=stmt.where(current_status==status)

    stmt=stmt.order_by(
        case((current_status==1,0),(current_status==0,1),else_=2),
        SeckillActivity.start_at.desc(),
        SeckillActivity.id.desc(),
    )
    result= await db.execute(stmt)
    return [(activity,state)for activity,state in result.all()]

async def get_by_id(
        db:DbSession,
        activity_id:int,
)->SeckillActivity|None:
    stmt=(
        select(SeckillActivity)
        .outerjoin(SeckillActivity.product)
        .options(contains_eager(SeckillActivity.product))
        .where(SeckillActivity.id==activity_id)
    )

    return (await db.execute(stmt)).scalar_one_or_none()


async def get_order_address(
        db:DbSession,
        user_id:int,
)->UserAddress|None:
    stmt=(
        select(UserAddress)
        .where(UserAddress.user_id==user_id)
        .order_by(UserAddress.is_default.desc(),UserAddress.id.desc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()

