from decimal import Decimal
from sqlalchemy import func, select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models import Product, Category, ProductImage

# 每种排序都以 id DESC 收尾:否则同销量的商品在分页时顺序不稳定,第 1、2页会重复
SORT_MAP = {
    "default": (Product.sales.desc(), Product.id.desc()),
    "sales_desc": (Product.sales.desc(), Product.id.desc()),
    "price_asc": (Product.price.asc(), Product.id.desc()),
    "price_desc": (Product.price.desc(), Product.id.desc()),
    "newest": (Product.created_at.desc(), Product.id.desc()),
}


# 生成已经转义好、可以直接给 LIKE 使用的字符串。
def _escaped_like(pattern: str) -> str:
    # % 和 _ 在 LIKE 里是通配符,用户搜 "100%" 会匹配到意外结果
    # 必须优先处理反斜杠\：如果用户原始输入自带\，后续新增的转义符会被干扰，导致匹配失效
    # 将原始文本里单个\替换成双\\
    # 再把%、_转义成 \%、\_，取消它们的通配符能力，仅作为普通字符查询
    pattern = pattern.replace("\\", "\\\\")
    pattern = pattern.replace("%", r"\%").replace("_", r"\_")
    return f"%{pattern}%"

# 返回商品列表和总数
async def list_paged(
        db: AsyncSession, *,
        category_ids: list[int] | None,
        keyword: str | None,
        min_price: Decimal | None,
        max_price: Decimal | None,
        sort: str,
        page: int,
        size: int,
) -> tuple[list[Product], int]:
    # 软删除和已下架的商品,任何列表接口都不能出现
    stmt = select(Product).where(Product.status == 1, Product.is_deleted == 0)

    # 分类列表不为空则查询与列表匹配的分类id
    if category_ids is not None:
        stmt = stmt.where(Product.category_id.in_(category_ids))
    # 关键字不为空则转义为可以被like 使用的字符串
    # 根据商品名称或者副标题进行匹配
    if keyword:
        # 前端 mock 是按「名 或 副标题」过滤的（filterProducts），后端要跟它一致
        pattern = _escaped_like(keyword)
        stmt = stmt.where(
            # escape="\\" 告诉Mysql \是转义字符
            Product.name.like(pattern, escape="\\")
            | Product.subtitle.like(pattern, escape="\\")
        )
    # 最高最低价不为空 需要进行查询筛选
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)

    # 总数要在加 ORDER BY / LIMIT 之前算,否则白算
    # subquery() 将查询语句包装成子查询
    # select_from() 指定这个 select 查询，从哪个表 / 子查询里面查数据
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    # 根据sort 解包SORT_MAP 进行排序 注意要用id 来兜底 避免可能出现的重复
    stmt = stmt.order_by(*SORT_MAP[sort]).offset((page - 1) * size).limit(size)
    items = list((await db.execute(stmt)).scalars().all())
    return items, total

# 通过销量排序 获取热门商品 crud层
async def list_hot(db: AsyncSession, *, limit: int) -> list[Product]:
    # 用 idx_products_hot (status, is_deleted, sales)：索引是升序的，ORDER BY sales DESC
    # 由反向索引扫描满足（FORCE INDEX 下 EXPLAIN = Backward index scan，无 filesort）。
    # 表只有 100 行时优化器会改判全表扫 + filesort —— 那是成本决策，不是索引没生效。
    stmt = (
        select(Product)
        .where(Product.status == 1, Product.is_deleted == 0)
        .order_by(Product.sales.desc())
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars().all())

# 获取商品详情和分类名
async def get_detail(db: AsyncSession, product_id: int) -> tuple[Product, str] | None:
    # 分类名跟商品一起 JOIN 出来，别在 service 里再查一次
    # 不加 selectinload 的话，异步下读 product.images 会抛 MissingGreenlet
    # selectinload在主查询完成后，自动收集父对象主键，并立即发起一条或多条使用 IN 条件的附加查询来批量加载关联对象。
    # `options()` 用来给当前这条 `select` 语句附加ORM 加载选项，控制关联对象怎么加载（预加载、懒加载等）
    stmt = (
        select(Product, Category.name)
        .join(Category, Product.category_id == Category.id)
        .options(selectinload(Product.images))
        .where(Product.id == product_id, Product.is_deleted == 0)
    )
    row = (await db.execute(stmt)).first()
    return (row[0], row[1]) if row else None


async def list_admin(
        db:AsyncSession,
        *,
        page:int,
        size:int,
        status:int|None,
        keyword:str|None,
        category_id:int|None,
        include_deleted:bool
)->tuple[list[Product],int]:

    filters=[]

    if status is not None:
        filters.append(Product.status==status)

    if keyword:
        filters.append(
            Product.name.like(_escaped_like(keyword),escape="\\")
        )
    if category_id is not None:
        filters.append(Product.category_id==category_id)

    if not include_deleted:
        filters.append(Product.is_deleted ==0)

    count_stmt=select(func.count()).select_from(Product).where(*filters)
    total=(await db.execute(count_stmt)).scalar_one()

    stmt=(
        select(Product)
        .where(*filters)
        .order_by(Product.id.desc())
        .offset((page-1)*size)
        .limit(size)
    )
    items=list((await db.execute(stmt)).scalars().all())

    return items,total


async def get_admin_detail(
        db:AsyncSession,
        product_id:int,
)->tuple[Product,str]|None:
    stmt=(
        select(Product,Category.name)
        .join(Category,Product.category_id==Category.id)
        .options(selectinload(Product.images))
        .where(Product.id==product_id)
    )
    row =(await db.execute(stmt)).first()

    return (row[0],row[1]) if row else None


async def create_with_images(
        db:AsyncSession,
        *,
        product_fields:dict,
        images:list[str]
)->Product:
    product=Product(**product_fields)
    db.add(product)
    await db.flush()

    db.add_all([
        ProductImage(
            product_id=product.id,
            url=url,
            sort_order=index,
        )
        for index,url in enumerate(images)
    ])
    await db.flush()

    return product

async def get_admin_for_update(
        db:AsyncSession,
        product_id:int,
)->Product|None:
    stmt=(
        select(Product)
        .where(Product.id==product_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (await db.execute(stmt)).scalar_one_or_none()

async def update_with_images(
        db:AsyncSession,
        product:Product,
        *,
        product_fields:dict,
        images:list[str]|None,
)->Product:
    for field,value in product_fields.items():
        setattr(product,field,value)

    if images is not None:
        await db.execute(
            delete(ProductImage).where(
                ProductImage.product_id==product.id
            )
        )
        db.add_all([
            ProductImage(
                product_id=product.id,
                url=url,
                sort_order=index,
            )
            for index,url in enumerate(images)
        ])

    await db.flush()
    return product


async def exists_in_category_for_update(
        db:AsyncSession,
        category_id:int,
)->bool:
    stmt=(
        select(Product.id)
        .where(Product.category_id==category_id)
        .limit(1)
        .with_for_update()
    )
    return (await db.execute(stmt)).scalar_one_or_none() is not None


