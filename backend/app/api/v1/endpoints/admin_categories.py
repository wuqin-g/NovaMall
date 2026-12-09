from arq.constants import result_key_prefix
from fastapi import APIRouter
from fastapi.params import Depends

from app.core.deps import require_admin, DbSession, RedisDep
from app.core.response import ApiResponse, success
from app.schemas.admin_category import AdminCategoryOut, CategoryCreateIn, CategoryUpdateIn
from app.services import admin_category as category_service


router=APIRouter(
    prefix="/admin/categories",
    tags=["后台-分类"],
    dependencies=[Depends(require_admin)]
)

@router.get(
    "",
    response_model=ApiResponse[list[AdminCategoryOut]],
)
async def list_categories(db:DbSession):
    return success(
        data=await category_service.list_categories(db)
    )

@router.post(
    "",
    status_code=201,
    response_model=ApiResponse[AdminCategoryOut]
)
async def create_category(
        data:CategoryCreateIn,
        db:DbSession,
        redis:RedisDep
):
    result=await category_service.create_category(db,data,redis=redis)
    return success(data=result,message="创建成功")


@router.put(
    "/{category_id}",
    response_model=ApiResponse[AdminCategoryOut],
)
async def update_category(
        category_id:int,
        data:CategoryUpdateIn,
        db:DbSession,
        redis:RedisDep
):
    result=await category_service.update_category(db,category_id,data,redis=redis)
    return success(data=result,message="更新成功")


@router.delete(
    "/{category_id}",
    response_model=ApiResponse[None]
)
async def delete_category(category_id:int,db:DbSession,redis:RedisDep):
    await category_service.delete_category(db,category_id,redis=redis)
    return success(message="删除成功")