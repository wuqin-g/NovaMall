from decimal import Decimal

from pydantic import BaseModel


class DashboardHotProductOut(BaseModel):
    product_id:int
    name:str
    main_image:str|None
    sales:int

class DashboardStatsOut(BaseModel):
    today_order_count:int
    today_sales_amount:Decimal
    total_user_count:int
    total_product_count:int
    pending_ship_count:int
    pending_payment_count:int
    hot_products:list[DashboardHotProductOut]
    