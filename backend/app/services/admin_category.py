from asyncio import timeout

from redis import RedisError
from redis.asyncio import Redis

from app.core.deps import DbSession
from app.core.exceptions import BizError, ErrorCode
from app.core.redis import category_tree_key
from app.crud import category as category_crud
from app.schemas.admin_category import AdminCategoryOut, CategoryCreateIn, CategoryUpdateIn
from app.crud import product as product_crud
from app.core.logging import logger



async def list_categories(db:DbSession)->list[AdminCategoryOut]:
    rows=await category_crud.get_all_ordered(db)

    nodes={
        category.id:AdminCategoryOut(
            id=category.id,
            parent_id=category.parent_id,
            name=category.name,
            icon=category.icon,
            sort_order=category.sort_order,
            is_active=category.is_active
        )
        for category in rows
    }
    roots:list[AdminCategoryOut]=[]

    for category in rows:
        node=nodes[category.id]

        if category.parent_id is None:
            roots.append(node)
        else:
            nodes[category.parent_id].children.append(node)

    return roots

async def _invalidate_category_tree(redis:Redis)->None:
    try:
        async with timeout(2.0):
            await redis.delete(category_tree_key())

    except (RedisError,TimeoutError) as exc:
        logger.warning("分类已写库，但分类树缓存删除失败 error={}",type(exc).__name__)




async def create_category(
        db:DbSession,
        data:CategoryCreateIn,
        *,
        redis:Redis
)->AdminCategoryOut:
    if data.parent_id is not None:
        parent=await category_crud.get_by_id(db,data.parent_id)

        if parent is None:
            raise BizError(
                ErrorCode.CATEGORY_NOT_FOUND,
                "父分类不存在",
                http_status=404
            )
        if parent.parent_id is not None:
            raise BizError(
                ErrorCode.VALIDATION,
                "只支持两级分类，不能在子分类下再建子分类",
                http_status=400
            )
    if await category_crud.exists_by_name(
        db,
        name=data.name,
        parent_id=data.parent_id,
    ):
        raise BizError(
            ErrorCode.VALIDATION,
            "同级下已存在同名分类",
            http_status=400
        )

    category=await category_crud.create(db,data.model_dump())

    result=AdminCategoryOut(
        id=category.id,
        parent_id=category.parent_id,
        name=category.name,
        icon=category.icon,
        sort_order=category.sort_order,
        is_active=category.is_active,
    )
    await db.commit()
    await _invalidate_category_tree(redis)
    return result

async def update_category(
        db:DbSession,
        category_id:int,
        data:CategoryUpdateIn,
        *,
        redis:Redis
)->AdminCategoryOut:
    category=await category_crud.get_for_update(db,category_id)
    if category is None:
        raise BizError(
            ErrorCode.CATEGORY_NOT_FOUND,
            "分类不存在",
            http_status=404,
        )
    updates=data.model_dump(exclude_unset=True)

    if "name" in updates and await category_crud.exists_by_name(
        db,
        name=updates["name"],
        parent_id=category.parent_id,
        exclude_id=category.id,
    ):
        raise BizError(
            ErrorCode.VALIDATION,
            "同级下已存在同名分类",
            http_status=400,
        )
    for field,value in updates.items():
        setattr(category,field,value)

    await db.flush()

    result=AdminCategoryOut.model_validate(category)
    children=await category_crud.get_children_ordered(db,category.id)
    result.children=[
        AdminCategoryOut.model_validate(child)
        for child in children
    ]
    await db.commit()
    await _invalidate_category_tree(redis)
    return result

async def delete_category(db:DbSession,category_id:int,*,redis:Redis)->None:
    category=await category_crud.get_for_update(db,category_id)
    if category is None:
        raise BizError(
            ErrorCode.CATEGORY_NOT_FOUND,
            "分类不存在",
            http_status=404
        )
    if await category_crud.has_children_for_update(db,category_id):
        raise BizError(
            ErrorCode.CATEGORY_NOT_EMPTY,
            "该分类下还有子分类，请先处理子分类",
            http_status=400
        )
    if await product_crud.exists_in_category_for_update(db,category_id):
        raise BizError(
            ErrorCode.CATEGORY_NOT_EMPTY,
            "该分类下还有商品（含软删除商品），无法删除",
            http_status=400
        )
    await category_crud.remove(db,category)
    await db.commit()
    await _invalidate_category_tree(redis)

