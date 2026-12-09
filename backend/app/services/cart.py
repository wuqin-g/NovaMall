import json
from datetime import datetime, timezone
from decimal import Decimal

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import DbSession
from app.core.exceptions import BizError, ErrorCode
from app.core.redis import cart_key
from app.models import Product
from app.schemas.cart import CartSummaryOut, CartItemOut
from app.schemas.product import ProductOut

CART_TTL = 30 * 24 * 3600     # 2592000 秒
MAX_QUANTITY=99


def _now_iso()->str:
    """获取当前时间"""
    return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")



async def _load_product(db:DbSession,ids:list[int])->dict[int,Product]:
    """批量查询商品"""
    if not ids:
        return {}
    rows=((await db.execute(select(Product)
        .where(Product.id.in_(ids))))
        .scalars().all())
    return {p.id:p for p in rows}


# 判断商品是否失效，库存剩余多少
def _judge(product:Product|None,quantity:int)->tuple[bool,str|None]:
    """判断商品状态（是否下架，是否售罄）"""
    # 顺序不能乱：先判空->再判删除/下架 ->最后判库存
    if product is None:
        return True,"商品已下架"
    if product.is_deleted==1:
        return True,"商品已下架"
    if product.status!=1:
        return True,"商品已下架"
    if product.stock<quantity:
        return True,"已售罄" if product.stock<=0 else f"库存仅剩{product.stock}件"
    return False,None



def _build_summary(raw:dict[str,str],products:dict[int,Product])->CartSummaryOut:
    """构建购物车摘要信息"""
    items:list[CartItemOut]=[]
    count=0         # 有效商品【件数】 （数量求和，不是种类数）
    selected_count=0
    total=Decimal("0.00")
    # 遍历所有键值对
    for pid_str,value in raw.items():
        pid =int(pid_str)               # 商品id
        data=json.loads(value)          # 将json转为字典
        product=products.get(pid)        # 根据商品id查商品详情
        invalid,reason=_judge(product,data["quantity"])

        items.append(CartItemOut(
            product_id=pid,
            quantity=data["quantity"],
            selected=data["selected"],
            added_at=data["added_at"],
            product=ProductOut.model_validate(product) if product else None,
            invalid=invalid,
            invalid_reason=reason
        ))
        # 没有失效才纳入计算
        if not invalid:
            count +=data["quantity"]
            if data["selected"]:
                selected_count+=data["quantity"]
                total+=product.price*data["quantity"]

    return CartSummaryOut(
        items=items,count=count,selected_count=selected_count,
        total_amount=total,pay_amount=total
    )


# 获取购物车
async def get_cart(db:DbSession,redis,user_id:int)->CartSummaryOut:
    """获取购物车摘要列表"""
    key=cart_key(user_id)
    # 根据key获取field和value
    raw=await redis.hgetall(key)
    if raw:
        await redis.expire(key,CART_TTL)  # 顺便续期

    products=await _load_product(db,[int(p) for p in raw])
    return _build_summary(raw,products)


# 添加商品进购物车
async def add_item(db:DbSession,redis,user_id:int,product_id:int,quantity:int)->CartSummaryOut:
    """添加商品到购物车"""
    product=await db.get(Product,product_id)
    if product is None or product.is_deleted==1:
        raise BizError(ErrorCode.PRODUCT_NOT_FOUND,"商品不存在",http_status=404)
    if product.status!=1:
        raise BizError(ErrorCode.PRODUCT_OFF_SHELF,"商品已下架",http_status=400)
    if product.stock<=0:
        raise BizError(ErrorCode.STOCK_NOT_ENOUGH,"该商品已售罄",http_status=400)

    key=cart_key(user_id)
    # 根据key和商品id查询购物车中是否已有该商品
    raw= await redis.hget(key,str(product_id))
    # 有则增加本次添加的数量 没有则直接赋值
    if raw:
        # 将json转为dict
        old=json.loads(raw)
        new_qty=old["quantity"]+quantity
        if new_qty>MAX_QUANTITY:
            raise BizError(ErrorCode.VALIDATION,"单个商品数量上限是99件")
        item={"quantity":new_qty,
              "selected":old["selected"],
              "added_at":old["added_at"]}
    else:
        item={"quantity":quantity,"selected":True,"added_at":_now_iso()}
    # 使用 Redis 事务管道进行原子化写入 极大地减少了网络往返时间（RTT）
    async with redis.pipeline(transaction=True) as pipe:
        pipe.hset(key,str(product_id),json.dumps(item,ensure_ascii=False))
        pipe.expire(key,CART_TTL)
        await pipe.execute()

    return await get_cart(db,redis,user_id)


async def update_item(db:AsyncSession,redis,user_id:int,
                      product_id:int,data)->CartSummaryOut:
    """更新购物车中指定商品的数量或选中状态。"""
    # 只提取用户修改的值
    patch=data.model_dump(exclude_unset=True)
    if not patch:
        raise BizError(ErrorCode.VALIDATION,"请至少传quantity或selected")

    key=cart_key(user_id)
    raw=await redis.hget(key,str(product_id))
    if raw is None:
        raise BizError(ErrorCode.NOT_FOUND,"购物车中没有该商品",http_status=404)
    # 将json转为字典
    item=json.loads(raw)
    if "quantity" in patch:
        qty=patch["quantity"]
        if qty<1 or qty>MAX_QUANTITY:
            raise BizError(ErrorCode.VALIDATION,"数量必须在1-99之间")
        product=await db.get(Product,product_id)
        if product is not None and qty>product.stock:
            raise BizError(ErrorCode.STOCK_NOT_ENOUGH,"改的数量超过当前库存",http_status=400)
        item["quantity"]=qty
    if "selected" in patch:
        item["selected"]=patch["selected"]

    async with redis.pipeline(transaction=True) as pipe:
        pipe.hset(key,str(product_id),json.dumps(item,ensure_ascii=False))
        pipe.expire(key,CART_TTL)
        await pipe.execute()

    return await get_cart(db,redis,user_id)

async def remove_item(
        db:AsyncSession,
        redis:Redis,
        user_id:int,
        product_id:int
)->CartSummaryOut:
    """移除购物车中的商品"""
    key=cart_key(user_id)

    async with redis.pipeline(transaction=True) as pipe:
        pipe.hdel(key,str(product_id))
        pipe.hgetall(key)
        pipe.expire(key,CART_TTL)
        _,raw,_=await pipe.execute()

    products=await _load_product(db,[int(pid) for pid in raw])
    return _build_summary(raw,products)


async def clear_cart(db:AsyncSession,redis,user_id:int)->CartSummaryOut:
    """清空购物车"""
    # 删除购物车 返回一个空的购物车
    await redis.delete(cart_key(user_id))
    return CartSummaryOut(items=[],count=0,selected_count=0,
                          total_amount=Decimal("0.00"),pay_amount=Decimal("0.00"))


async def select_all(db:AsyncSession,redis,user_id:int,
                     selected:bool)->CartSummaryOut:
    """全选购物车中的商品"""
    key=cart_key(user_id)
    raw=await redis.hgetall(key)
    # 没有查到就返回一个空列表
    if not raw:
        return await get_cart(db,redis,user_id)
    # 加载全部商品
    products= await _load_product(db,[int(p) for p in raw])
    async with redis.pipeline(transaction=True) as pipe:
        for pid_str,value in raw.items():
            item=json.loads(value)
            p=products.get(int(pid_str))
            # 判断商品有效性
            valid=(p is not None and p.is_deleted==0
                   and p.status==1 and p.stock>0)
            # 处理无效商品
            if not valid:
                if item["selected"]:
                    item["selected"]=False
                    pipe.hset(key,pid_str,json.dumps(item,ensure_ascii=False))
                continue
            if item["selected"]!=selected:
                item["selected"]=selected
                pipe.hset(key,pid_str,json.dumps(item,ensure_ascii=False))
        # 重置过期时间
        pipe.expire(key,CART_TTL)
        await pipe.execute()

    return await get_cart(db,redis,user_id)
