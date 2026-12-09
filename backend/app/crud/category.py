from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Category

# 获取还在启用的分类列表
async def get_active_ordered(db:AsyncSession)->list[Category]:
    result=await db.execute(
        select(Category)
        # 软标记，软删除
        .where(Category.is_active==1)
        .order_by(Category.sort_order.desc(),Category.id)
    )
    return list(result.scalars().all())

# 查询顶级分类下的子分类
async def get_child_ids(db: AsyncSession, parent_id: int) -> list[int]:
    result = await db.execute(
        select(Category.id).where(Category.parent_id == parent_id)
    )
    return list(result.scalars().all())

async def get_by_id(
        db:AsyncSession,
        category_id:int,
)->Category|None:
    return await db.get(Category,category_id)

async def get_all_ordered(db:AsyncSession)->list[Category]:
    stmt=select(Category).order_by(
        Category.sort_order.desc(),
        Category.id.desc(),
    )
    result=await db.execute(stmt)
    return list(result.scalars().all())

async def exists_by_name(
        db:AsyncSession,
        *,
        name:str,
        parent_id:int|None,
        exclude_id:int|None=None,
)->bool:
    parent_condition=(
        Category.parent_id.is_(None)
        if parent_id is None
        else Category.parent_id==parent_id
    )
    stmt=(
        select(Category.id)
        .where(
            parent_condition,
            Category.name==name,
        )
        .limit(1)
    )
    if exclude_id is not None:
        stmt=stmt.where(Category.id!=exclude_id)

    return (await db.execute(stmt)).scalar_one_or_none() is not None

async def create(db:AsyncSession,fields:dict)->Category:
    category=Category(**fields)
    db.add(category)
    await db.flush()
    return category

async def get_for_update(
        db:AsyncSession,
        category_id:int,
)->Category|None:
    stmt=(
        select(Category)
        .where(Category.id==category_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def get_children_ordered(
        db:AsyncSession,
        parent_id:int,
)->list[Category]:
    stmt=(
        select(Category)
        .where(Category.parent_id==parent_id)
        .order_by(Category.sort_order.desc(),Category.id.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def has_children_for_update(
        db:AsyncSession,
        parent_id:int,
)->bool:
    stmt=(
        select(Category.id)
        .where(Category.parent_id==parent_id)
        .limit(1)
        .with_for_update()
    )
    return (await db.execute(stmt)).scalar_one_or_none() is not None

async def remove(db:AsyncSession,category:Category)->None:
    await db.delete(category)
    await db.flush()