from asyncio import timeout

from redis import RedisError
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import product_detail_key,product_null_key
from app.crud import category as category_crud
from app.core.exceptions import BizError, ErrorCode
from app.core.response import paginate
from app.core.logging import logger
from app.crud import product as product_crud
from app.schemas.admin_product import AdminProductOut, AdminProductDetailOut, ProductCreateIn, ProductUpdateIn, \
    ProductStatusUpdate
from app.schemas.product import ProductOut


async def list_products(
        db:AsyncSession,
        *,
        page:int,
        size:int,
        status:int|None,
        keyword:str|None,
        category_id:int|None,
        include_deleted:bool
)->dict:
    items,total=await product_crud.list_admin(
        db,
        page=page,
        size=size,
        status=status,
        keyword=keyword,
        category_id=category_id,
        include_deleted=include_deleted
    )

    out=[AdminProductOut.model_validate(item)for item in items]
    return paginate(out,total,page,size)

async def get_product_detail(
        db:AsyncSession,
        product_id:int,
)->AdminProductDetailOut:
    found= await product_crud.get_admin_detail(db,product_id)
    if found is None:
        raise BizError(
            ErrorCode.PRODUCT_NOT_FOUND,
            "商品不存在",
            http_status=404
        )
    product,category_name=found

    return AdminProductDetailOut(
        **AdminProductOut.model_validate(product).model_dump(),
        description=product.description,
        unit=product.unit,
        category_name=category_name,
        images=[image.url for image in product.images],
        created_at=product.created_at

    )

async def create_product(
        db:AsyncSession,
        data:ProductCreateIn,
        *,
        redis:Redis
)->ProductOut:
    if data.price<=0:
        raise BizError(
            ErrorCode.VALIDATION,
            "price必须大于0",
            http_status=400
        )
    if data.stock<0:
        raise BizError(
            ErrorCode.VALIDATION,
            "stock不能小于0",
            http_status=400,
        )
    category=await category_crud.get_by_id(db,data.category_id)
    if category is None or category.is_active!=1:
        raise BizError(
            ErrorCode.CATEGORY_NOT_FOUND,
            "分类不存在或已停用",
            http_status=404
        )
    product=await product_crud.create_with_images(
        db,
        product_fields= data.model_dump(exclude={"images"}),
        images=data.images,
    )
    result=ProductOut.model_validate(product)
    await db.commit()
    await _invalidate_product_detail(redis,result.id)

    return result

async def _invalidate_product_detail(redis:Redis,product_id:int)->None:
    try:
        async with timeout(2.0):
            await redis.delete(
                product_detail_key(product_id),
                product_null_key(product_id)
            )
    except (RedisError,TimeoutError) as exc:
        logger.warning(
            "商品已写库，但详情缓存删除失败 product_id={} error={}",
            product_id,
            type(exc).__name__
        )





async def update_product(
        db:AsyncSession,
        product_id:int,
        data:ProductUpdateIn,
        *,
        redis:Redis
)->ProductOut:
    updates=data.model_dump(exclude_unset=True)

    if "price" in updates and updates["price"]<=0:
        raise BizError(
            ErrorCode.VALIDATION,
            "price必须大于0",
            http_status=400
        )
    if "stock" in updates and updates["stock"]<0:
        raise BizError(
            ErrorCode.VALIDATION,
            "stock不能小于0",
            http_status=400
        )
    product=await product_crud.get_admin_for_update(db,product_id)
    if product is None or product.is_deleted==1:
        raise BizError(
            ErrorCode.PRODUCT_NOT_FOUND,
            "商品不存在",
            http_status=404
        )
    if "category_id" in updates:
        category=await category_crud.get_by_id(
            db,
            updates["category_id"]
        )
        if category is None or category.is_active!=1:
            raise BizError(
                ErrorCode.CATEGORY_NOT_FOUND,
                "分类不存在或已停用",
                http_status=404,
            )
    images=updates.pop("images",None)
    product=await product_crud.update_with_images(
        db,
        product,
        product_fields=updates,
        images=images,
    )
    result=ProductOut.model_validate(product)
    await db.commit()

    await _invalidate_product_detail(redis,product_id)

    return result

async def delete_product(
        db:AsyncSession,
        product_id:int,
        *,
        redis:Redis,
)->None:
    product=await product_crud.get_admin_for_update(db,product_id)

    if product is None or product.is_deleted==1:
        raise BizError(
            ErrorCode.PRODUCT_NOT_FOUND,
            "商品不存在",
            http_status=404
        )
    product.is_deleted=1
    product.status=0
    await db.commit()
    await _invalidate_product_detail(redis,product_id)


async def set_product_status(
        db:AsyncSession,
        product_id:int,
        data:ProductStatusUpdate,
        *,
        redis:Redis
)->ProductOut:
    product=await product_crud.get_admin_for_update(db,product_id)

    if product is None or product.is_deleted==1:
        raise BizError(
            ErrorCode.PRODUCT_NOT_FOUND,
            "商品不存在",
            http_status=404,
        )
    product.status=data.status

    result=ProductOut.model_validate(product)
    await db.commit()
    await _invalidate_product_detail(redis,product_id)
    return result





