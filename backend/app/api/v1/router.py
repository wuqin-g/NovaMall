from fastapi import APIRouter
from app.api.v1.endpoints import (auth, health, product,
                                  cart, users, orders,
                                  coupons, admin_coupons,
                                  files, admin_dashboard, admin_products, admin_order, admin_categories, admin_users,
                                  seckill, reviews)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(health.router)
api_router.include_router(product.categories_router)
api_router.include_router(product.products_router)
api_router.include_router(cart.router)
api_router.include_router(users.router)
api_router.include_router(orders.router)
api_router.include_router(coupons.router)
api_router.include_router(admin_coupons.router)
api_router.include_router(files.router)
api_router.include_router(admin_dashboard.router)
api_router.include_router(admin_products.router)
api_router.include_router(admin_order.router)
api_router.include_router(admin_categories.router)
api_router.include_router(admin_users.router)
api_router.include_router(seckill.router)
api_router.include_router(reviews.router)



