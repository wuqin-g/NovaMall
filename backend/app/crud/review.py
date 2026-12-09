from decimal import Decimal

from sqlalchemy import case,func,select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OrderItem
from app.models.review import Review
from app.models.user import User

async def get_stats(
        db:AsyncSession,
        product_id:int,
)->tuple[int,Decimal|None,list[int]]:
    stmt=select(
        func.count(Review.id),
        func.avg(Review.rating),
        *[
            func.count(case((Review.rating==star,1)))
            for star in range(1,6)
        ]
    ).where(Review.product_id==product_id)

    row=(await db.execute(stmt)).one()

    return (
        int(row[0]),
        row[1],
        [int(count) for count in row[2:]]
    )

async def list_paged(
        db:AsyncSession,
        product_id:int,
        *,
        page:int,
        size:int,
        rating:int|None,
)->list[tuple[Review,str,str|None]]:
    stmt=(
        select(Review,User.username,User.avatar)
        .join(User,Review.user_id==User.id)
        .where(Review.product_id==product_id)
    )

    if rating is not None:
        stmt=stmt.where(Review.rating==rating)

    stmt=(
        stmt.order_by(
            Review.created_at.desc(),
            Review.id.desc()
        )
        .offset((page-1)*size)
        .limit(size)
    )

    rows=(await db.execute(stmt)).all()

    return [
        (review,username,avatar)
        for review,username,avatar in rows
    ]


async def has_order_product(
        db:AsyncSession,
        order_id:int,
        product_id:int,
)->bool:
    stmt=(
        select(OrderItem.id)
        .where(
            OrderItem.order_id==order_id,
            OrderItem.product_id ==product_id,
        )
        .limit(1)
    )

    return (
        (await db.execute(stmt)).scalar_one_or_none()
        is not None
    )


async def create(
        db:AsyncSession,
        review:Review,
)->Review:
    db.add(review)
    await db.flush()
    await db.refresh(review)

    return review
