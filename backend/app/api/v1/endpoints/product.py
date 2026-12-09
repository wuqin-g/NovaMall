from app.core.deps import DbSession, RedisDep
from app.core.response import success, ApiResponse
from app.schemas.review import ReviewListOut
from app.services import product as product_service
from decimal import Decimal
from typing import Literal
from fastapi import APIRouter, Query
from app.core.response import paginate
from app.schemas.product import CategoryOut, ProductOut, ProductDetailOut
from app.services import review as review_service

categories_router=APIRouter(prefix="/categories",tags=["商品"])

@categories_router.get("")
async def list_categories(db:DbSession,redis:RedisDep):
    """分类树。一次查出全部启用分类，在内存里拼成树。"""
    return success(data=await product_service.get_cached_category_tree(db,redis))

products_router = APIRouter(prefix="/products", tags=["商品"])

# ⚠️  /hot 必须声明在 /{product_id}前面,否则 "hot" 会被当成 int 解析 → 422
@products_router.get("/hot")
# 热销商品 放在主页
async def hot_products(
        db: DbSession, # 依赖项 异步会话
        limit: int = Query(10, ge=1, le=50), # 取几条 默认10 最小1 最大50
):
    items = await product_service.get_hot(db, limit=limit)  # 获取商品列表
    # 将列表赋给p,校验ORM 对象并生成模型实例
    return success(data=[ProductOut.model_validate(p) for p in items])


@products_router.get("")
# 商品列表
async def list_products(
        db: DbSession,
        page: int = Query(1, ge=1),  # 页数
        size: int = Query(20, ge=1, le=100), # 每页数量
        category_id: int | None = None, # 商品分类
        keyword: str | None = Query(None, max_length=50), # 关键字
        min_price: Decimal | None = None, # 最低价
        max_price: Decimal | None = None, # 最高价
        # 排序  默认 价格升序 价格降序 销量降序 最新
        # `Literal`：限定变量只能是指定的几个固定字面常量
        sort: Literal["default", "price_asc", "price_desc", "sales_desc", "newest"] = "default",
):
    # 商品列表 总量
    items, total = await product_service.list_products(
        db,
        category_id=category_id, keyword=keyword,
        min_price=min_price, max_price=max_price,
        sort=sort, page=page, size=size,
    )
    # 将列表赋给p,校验ORM 对象并生成模型实例
    out = [ProductOut.model_validate(p) for p in items]
    return success(data=paginate(out, total, page, size))



@products_router.get("/{product_id}")
# 商品详情
async def product_detail(db: DbSession,redis:RedisDep, product_id: int):
    detail = await product_service.get_product_detail(db,redis,product_id)
    return success(data=detail)

@products_router.get(
    "/{product_id}/reviews",
    response_model=ApiResponse[ReviewListOut],
)
async def list_product_reviews(
        product_id:int,
        db:DbSession,
        page:int=Query(1,ge=1),
        size:int=Query(20,ge=1,le=100),
        rating:int|None=Query(None,ge=1,le=5)
):
    return success(
        data=await review_service.list_reviews(
            db,
            product_id,
            page=page,
            size=size,
            rating=rating
        )
    )
