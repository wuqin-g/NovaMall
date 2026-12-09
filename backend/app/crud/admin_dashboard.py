from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, select, func, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Order, User, Product

PAID_STATUSES=("paid","shipped","finished")

async def get_order_stats(
        db:AsyncSession,
        *,
        today_start:datetime,
        tomorrow_start:datetime
)->tuple[int,Decimal,int,int]:
    created_today=and_(
        Order.created_at>=today_start,
        Order.created_at<tomorrow_start
    )
    stmt=select(
        func.count(case((created_today,1))).label("today_order_count"),
        # coalesce 防止空表 sum求和后为NULL
        func.coalesce(
            func.sum(
                case(
                    (
                    and_(created_today,Order.status.in_(PAID_STATUSES)),
                    Order.pay_amount,
                    ),
                    else_=0,
                )
            ),
            0
        ).label("today_sales_amount"),
    func.count(case((Order.status=="paid",1))).label("pending_ship_count"),
    func.count(case((Order.status=="pending",1))).label("pending_payment_count"),
    )
    row=(await db.execute(stmt)).one()
    return row[0],Decimal(row[1]),row[2],row[3]

async def count_users(db:AsyncSession)->int:
    stmt=select(func.count()).select_from(User)
    return (await db.execute(stmt)).scalar_one()

async def count_products(db:AsyncSession)->int:
    stmt=(
        select(func.count())
        .select_from(Product)
        .where(Product.is_deleted==0)
    )
    return (await db.execute(stmt)).scalar_one()







