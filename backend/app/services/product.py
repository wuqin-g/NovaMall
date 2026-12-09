from asyncio import sleep, timeout
from decimal import Decimal
from random import randint
from uuid import uuid4

from pydantic import ValidationError, TypeAdapter

from app.core.logging import logger
from redis import Redis, RedisError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import BizError, ErrorCode
from app.core.redis import product_detail_key, product_null_key, release_lock, acquire_lock, category_tree_key
from app.crud import category as category_crud
from app.models import Product
from app.crud import product as product_crud
from app.schemas.product import ProductDetailOut, ProductOut, CategoryOut


# 获取分类树列表
async def get_category_tree(db:AsyncSession)->list[dict]:
    rows=await category_crud.get_active_ordered(db)

    # 索引
    # 按照id建立字典，children这个列表用来放次级分类的字典
    nodes={
        c.id:{
            "id":c.id,"name":c.name,"icon":c.icon,
            "sort_order":c.sort_order,"children":[]
        }
        for c in rows
    }

    roots=[]
    for c in rows:
        # 顶级分类直接加入roots[] 列表
        if c.parent_id is None:
            roots.append(nodes[c.id])
        else:
            # 不是顶级分类 从上面建立的字典中获取然后加入到父分类的children中
            # 拿c的父分类id作为key来查找父分类，然后插入
            parent=nodes.get(c.parent_id)
            if parent:
                parent["children"].append(nodes[c.id])
    return roots

_category_tree_adapter=TypeAdapter(list[CategoryOut])

async def get_cached_category_tree(
        db:AsyncSession,
        redis:Redis
)->list[CategoryOut]:
    key=category_tree_key()
    cache_available=True

    try:
        async with timeout(2.0):
            cached=await redis.get(key)
        if cached is not None:
            return _category_tree_adapter.validate_json(cached)
    except ValidationError:
        logger.warning("分类树缓存格式无效")
    except(RedisError,TimeoutError) as exc:
        cache_available =False
        logger.warning("读取分类树缓存失败 error={}",type(exc).__name__)

    tree=_category_tree_adapter.validate_python(await get_category_tree(db))

    if cache_available:
        try:
            async with timeout(2.0):
                await redis.set(key,_category_tree_adapter.dump_json(tree),ex=3600)
        except (RedisError,TimeoutError) as exc:
            logger.warning("写入分类树缓存失败 error={}",type(exc).__name__)

    return tree


# 获取商品列表 返回一个元组 （商品列表，商品总量）
async def list_products(
          db: AsyncSession, *,
          category_id: int | None,
          keyword: str | None,
          min_price: Decimal | None,
          max_price: Decimal | None,
          sort: str,
          page: int,
          size: int,
) -> tuple[list[Product], int]:
    # 最低价和最高价可以为空，但是最低价不能高于最高价
    if min_price is not None and max_price is not None and min_price > max_price:
        raise BizError(ErrorCode.VALIDATION, "min_price 不能大于 max_price")

    category_ids = None

    if category_id is not None:
        # 传顶级分类时,要把它所有子分类的商品一起纳入
        category_ids = [category_id, *await category_crud.get_child_ids(db, category_id)]

    return await product_crud.list_paged(
        db,
        category_ids=category_ids,
        keyword=keyword,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
        page=page,
        size=size,
    )

# 获取热门商品列表 service 层只做编排和业务判断，SQL 一律在 crud
async def get_hot(db: AsyncSession, *, limit: int) -> list[Product]:
    return await product_crud.list_hot(db, limit=limit)



async def get_product_detail(
        db:AsyncSession,
        redis:Redis,
        product_id:int
)->ProductDetailOut:
    lock_key =f"lock:product:{product_id}"
    token=uuid4().hex

    try:
        for _ in range(20):
            cached =await _read_product_detail_cache(redis,product_id)
            if cached is not None:
                return cached

            token =await acquire_lock(redis,lock_key,ttl=5)
            if token:
                try:
                    cached=await _read_product_detail_cache(redis,product_id)
                    if cached is not None:
                        return cached
                    return await _load_product_detail(db,redis,product_id)
                finally:
                    try:
                        await release_lock(redis,lock_key,token)
                    except RedisError as exc:
                        logger.warning(
                            "商品详情释放缓存锁失败 product_id={} error={}",
                            product_id,
                            type(exc).__name__
                        )

            await  sleep(0.05)

    except RedisError as exc:
        logger.warning(
            "商品详情缓存不可用 product_id={} error={}",
            product_id,
            type(exc).__name__
        )
        return await _load_product_detail(db,None,product_id)
    raise BizError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        "商品详情正在加载，请稍后重试",
        http_status=503
    )

async def _read_product_detail_cache(
        redis:Redis,product_id:int
)->ProductDetailOut|None:
    cached,missing=await redis.mget(
        product_detail_key(product_id),product_null_key(product_id)
    )
    if cached is not None:
        try:
            return ProductDetailOut.model_validate_json(cached)
        except ValidationError:
            logger.warning("商品详情缓存格式无效 product_id={}",product_id)

    if missing is not None:
        raise BizError(ErrorCode.PRODUCT_NOT_FOUND,"商品不存在",http_status=404)

    return None

async def _load_product_detail(
        db:AsyncSession,
        redis:Redis|None,
        product_id:int
)->ProductDetailOut:
    logger.debug("商品详情查库 product_id={}",product_id)
    found =await product_crud.get_detail(db,product_id)

    if found is None:
        if redis is not None:
            try:
                await redis.set(product_null_key(product_id),"",ex=30)
            except RedisError as exc:
                logger.warning(
                    "商品详情写空值缓存失败 product_id={} error={}",
                    product_id,
                    type(exc).__name__
                )

        raise BizError(ErrorCode.PRODUCT_NOT_FOUND,"商品不存在",http_status=404)

    product,category_name=found
    if product.status != 1:
        raise BizError(ErrorCode.PRODUCT_OFF_SHELF,message="商品已下架",http_status=400)

    detail=ProductDetailOut(
        **ProductOut.model_validate(product).model_dump(),
        description=product.description,
        unit=product.unit,
        category_name=category_name,
        images=[img.url for img in product.images],
        created_at=product.created_at,
    )
    if redis is not None:
        try:
            ttl=randint(45,60)
            await redis.set(product_detail_key(product_id),detail.model_dump_json(),ex=ttl)
        except RedisError as exc:
            logger.warning(
                "商品详情写入缓存失败 product_id={} error={}",
                product_id,
                type(exc).__name__
            )

    return detail


