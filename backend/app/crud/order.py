from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.core.deps import DbSession
from app.models import Order, User, OrderItem


async def get_with_items_and_user(db:DbSession,order_id:int)->tuple[Order,str]|None:
    # username 跟订单一起JOIN出来，别在service里再查一次
    # selectinload 必须带，异步下懒加载order。items会抛MissingFGreenlet。
    stmt=(
        select(Order,User.username)
        .join(User,Order.user_id==User.id)
        .options(selectinload(Order.items))
        .where(Order.id==order_id)

    )
    row=(await db.execute(stmt)).first()
    return (row[0],row[1]) if row else None


async def list_by_user(
        db:DbSession,
        user_id:int,
        *,
        status:str|None,
        page:int,
        size:int
)->tuple[list[tuple[Order,str]],int]:
    conditions=[Order.user_id==user_id]
    if status:
        conditions.append(Order.status==status)

    count_stmt=select(func.count()).select_from(Order).where(*conditions)
    total=(await db.execute(count_stmt)).scalar_one()

    stmt=(
        select(Order,User.username)
        .join(User,Order.user_id==User.id)
        .options(selectinload(Order.items))
        .where(*conditions)
        .order_by(Order.created_at.desc(),Order.id.desc())
        .offset((page-1)*size)
        .limit(size)
    )
    rows=(await db.execute(stmt)).all()
    return [(row[0],row[1]) for row in rows],total

async def get_by_order_no(
        db:DbSession,
        order_no:str
)->tuple[Order,str]|None:
    stmt=(
        select(Order,User.username)
        .join(User,Order.user_id==User.id)
        .options(selectinload(Order.items))
        .where(Order.order_no==order_no)
    )
    row =(await db.execute(stmt)).first()
    return (row[0],row[1]) if row else None


async def get_for_update_by_order_no(
        db:DbSession,
        order_no:str,
)->Order|None:
    stmt=(
        select(Order)
        .where(Order.order_no==order_no)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (await db.execute(stmt)).scalar_one_or_none()

async def list_items_by_order_id(
        db:DbSession,
        order_id:int
)->list[OrderItem]:
    stmt=(
        select(OrderItem)
        .where(OrderItem.order_id==order_id)
        .order_by(OrderItem.product_id,OrderItem.id)
    )
    return list((await db.execute(stmt)).scalars().all())

async def list_admin(
        db:DbSession,
        *,
        status:str|None,
        order_no:str|None,
        user_id:int|None,
        page:int,
        size:int
)->tuple[list[tuple[Order,str]],int]:
    conditions=[]

    if status is not None:
        conditions.append(Order.status==status)

    if order_no:
        pattern=(
            order_no.replace("\\","\\\\")
            .replace("%",r"\%")
            .replace("_",r"\_")
        )
        conditions.append(
            Order.order_no.like(f"%{pattern}%",escape="\\")
        )

    if user_id is not None:
        conditions.append(Order.user_id==user_id)

    count_stmt=(
        select(func.count())
        .select_from(Order)
        .where(*conditions)
    )
    total=(await db.execute(count_stmt)).scalar_one()

    stmt=(
        select(Order,User.username)
        .join(User,Order.user_id==User.id)
        .options(selectinload(Order.items))
        .where(*conditions)
        .order_by(Order.created_at.desc(),Order.id.desc())
        .offset((page-1)*size)
        .limit(size)
    )
    rows=(await db.execute(stmt)).all()

    return [(row[0],row[1])for row in rows],total

async def list_expired_order_nos(
        db:DbSession,
        *,
        cutoff:datetime,
        limit:int=100,
)->list[str]:
    stmt=(
        select(Order.order_no)
        .where(
            Order.status=="pending",
            Order.created_at<=cutoff,
        )
        .order_by(
            Order.created_at,
            Order.id,
        )
        .limit(limit)
    )
    return list(
        (await db.execute(stmt)).scalars().all()
    )
