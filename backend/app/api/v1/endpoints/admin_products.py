from fastapi import APIRouter, Depends, Query

from app.core.deps import require_admin, DbSession, RedisDep
from app.core.response import ApiResponse, PageData, success
from app.schemas.admin_product import AdminProductOut, AdminProductDetailOut, ProductCreateIn, ProductUpdateIn, \
    ProductStatusUpdate
from app.schemas.product import ProductOut
from app.services import admin_product as product_service

router=APIRouter(
    prefix="/admin/products",
    tags=["后台-商品"],
    dependencies=[Depends(require_admin)]
)

@router.get("",response_model=ApiResponse[PageData[AdminProductOut]])
async def list_products(
        db:DbSession,
        page:int=Query(1,ge=1),
        size:int=Query(20,ge=1,le=100),
        status:int|None=Query(None,ge=0,le=1),
        keyword:str|None=Query(None,max_length=50),
        category_id:int|None=Query(None),
        include_deleted:bool=Query(True)
):
    return success(
        data=await product_service.list_products(
            db,
            page=page,
            size=size,
            status=status,
            keyword=keyword,
            category_id=category_id,
            include_deleted=include_deleted,
        )
    )

@router.get("/{product_id}",response_model=ApiResponse[AdminProductDetailOut])
async def get_product_detail(product_id:int,db:DbSession):
    return success(
        data=await product_service.get_product_detail(db,product_id)
    )

@router.post(
    "",
    status_code=201,
    response_model=ApiResponse[ProductOut]
)
async def create_product(
        data:ProductCreateIn,
        db:DbSession,
        redis:RedisDep
):
    product =await  product_service.create_product(db,data,redis=redis)
    return success(data=product,message="创建成功")

@router.put(
    "/{product_id}",
    response_model=ApiResponse[ProductOut],
)
async def update_product(
        product_id:int,
        data:ProductUpdateIn,
        db:DbSession,
        redis:RedisDep
):
    updated =await product_service.update_product(
        db,
        product_id,
        data,
        redis=redis
    )

    return success(data=updated,message="更新成功")


@router.delete(
    "/{product_id}",
    response_model=ApiResponse[None]
)
async def delete_product(
        product_id:int,
        db:DbSession,
        redis:RedisDep
):
    await product_service.delete_product(db,product_id,redis=redis)
    return success(message="删除成功")

@router.put(
    "/{product_id}/status",
    response_model=ApiResponse[ProductOut],
)
async def set_product_status(
        product_id:int,
        data:ProductStatusUpdate,
        db:DbSession,
        redis:RedisDep
):
    updated = await product_service.set_product_status(db,product_id,data,redis=redis)
    return success(data=updated,message="已上架" if data.status==1 else "已下架")
