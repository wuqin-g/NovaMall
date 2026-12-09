from datetime import timezone, timedelta, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.admin_dashboard import DashboardStatsOut, DashboardHotProductOut
from app.crud import admin_dashboard as dashboard_crud
from app.crud import product as product_crud

CN_TIMEZONE=timezone(timedelta(hours=8))


async def get_stats(db:AsyncSession)->DashboardStatsOut:
    now_cn=datetime.now(CN_TIMEZONE)
    today_start_cn=now_cn.replace(hour=0,minute=0,second=0,microsecond=0)
    tomorrow_start_cn=today_start_cn+timedelta(days=1)
    today_start=today_start_cn.astimezone(timezone.utc).replace(tzinfo=None)
    tomorrow_start=tomorrow_start_cn.astimezone(timezone.utc).replace(tzinfo=None)

    today_count,today_sales,pending_ship,pending_payment=(
        await dashboard_crud.get_order_stats(
            db,
            today_start=today_start,
            tomorrow_start=tomorrow_start,
        )
    )
    user_count=await dashboard_crud.count_users(db)
    product_count=await dashboard_crud.count_products(db)
    hot_products=await product_crud.list_hot(db,limit=5)

    return DashboardStatsOut(
        today_order_count=today_count,
        today_sales_amount=today_sales.quantize(Decimal("0.01")),
        total_user_count=user_count,
        total_product_count=product_count,
        pending_ship_count=pending_ship,
        pending_payment_count=pending_payment,
        hot_products=[
            DashboardHotProductOut(
                product_id=product.id,
                name=product.name,
                main_image=product.main_image,
                sales=product.sales
            )
            for product in hot_products
        ]
    )


