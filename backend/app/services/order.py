import json
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from enum import StrEnum

from sqlalchemy import select
from dataclasses import dataclass


from app.core.exceptions import BizError, ErrorCode
from app.core.redis import cart_key
from app.crud import address as address_crud
from app.crud import coupon as coupon_crud
from app.core.deps import DbSession
from app.models import User, Product,Order,OrderItem
from app.models.coupon import Coupon, UserCoupon

from sqlalchemy.exc import IntegrityError
from app.core.logging import logger
from app.crud  import order as order_crud
from app.utils.order_no import gen_order_no, gen_trade_no
from app.schemas.order import (
    OrderItemOut,OrderPreviewOut,OrderPreviewIn,UserCouponOut,
    CreateOrderIn,OrderOut
)



TWO=Decimal("0.01")
FREE_FREIGHT_THRESHOLD=Decimal("99.00")
BASE_FREIGHT=Decimal("12.00")

UNSET:object=object()

def q2(value:Decimal)->Decimal:
    # 四舍五入 保留两位小数
    return value.quantize(TWO,rounding=ROUND_HALF_UP)


def calc_freight(total:Decimal)->Decimal:
    # 运费按【优惠前】的商品总额算，否则凑单用卷后运费会反复横跳
    return Decimal("0.00") if total>=FREE_FREIGHT_THRESHOLD else BASE_FREIGHT


def calc_coupon_discount(coupon:Coupon,total:Decimal)->Decimal:
     # 这张卷在total金额下能抵扣多少
     # 满减卷四舍五入后直接返回
    if coupon.type=="full_reduction":
        return q2(coupon.amount)
     # 先计算折扣率 然后乘以总金额 最后和最大减多少比较
    rate=coupon.discount if coupon.discount is not None else Decimal("1")
    d=q2(total*(Decimal("1")-rate))
    if coupon.max_discount is not None:
        d=min(d,q2(coupon.max_discount))
    return d

def _usable(uc:UserCoupon,total:Decimal,now:datetime)->bool:
    c=uc.coupon
    return (
        uc.status=="unused"
        and uc.expired_at>now
        and c.is_active==1
        and c.start_at<=now<=c.end_at
        and total>=c.threshold
        and calc_coupon_discount(c,total)>0
    )

async def _resolve_coupon(
        db:DbSession,user_id:int,uc_id:int,total:Decimal,now:datetime,*,for_update:bool=False
)->UserCoupon:
    uc=await coupon_crud.get_owned(db,uc_id,user_id,for_update=for_update)
    if uc is None:
        raise BizError(ErrorCode.COUPON_NOT_FOUND,"优惠卷不存在",http_status=404)
    if uc.status =="used":
        raise BizError(ErrorCode.COUPON_USED,"该优惠卷已被使用",http_status=400)
    c=uc.coupon
    if (
        uc.status=="expired"
        or uc.expired_at<=now
        or not(c.is_active==1 and c.start_at<=now<=c.end_at)
    ):
        raise BizError(ErrorCode.COUPON_OUT_OF_DATE,"该优惠卷不在有效期")
    if total<c.threshold:
        raise BizError(ErrorCode.COUPON_THRESHOLD_NOT_MET,"订单金额未达到优惠卷使用门槛")
    return uc

@dataclass
class PricedCart:
    items:list[OrderItemOut]
    total_amount:Decimal
    freight_amount:Decimal
    discount_amount:Decimal
    pay_amount:Decimal
    user_coupon:UserCoupon|None
    available_coupons:list[UserCoupon]
    best_coupon_id:int|None
    products:dict[int,Product]

async def price_cart(
        db:DbSession,
        redis,
        user:User,
        cart_item_ids:list[int],
        coupon_id:int|None=UNSET,
        *,for_update:bool=False
)->PricedCart:
    """计算购物车中选中商品的总价格"""
    if not cart_item_ids:
        raise BizError(ErrorCode.VALIDATION,"请先选择要结算的商品")

    # 查询用户所有购物车商品
    raw=await redis.hgetall(cart_key(user.id))
    entries:list[tuple[int,dict]]=[]
    for pid in cart_item_ids:
        value=raw.get(str(pid))
        if value is not None:
            entries.append((pid,json.loads(value)))
    if not entries:
        raise BizError(ErrorCode.CART_EMPTY,"购物车里没有要结算的商品")
    # 所有事务都必须以相同顺序加锁，否则会出现死锁
    stmt=select(Product).where(Product.id.in_(pid for pid,_ in entries)).order_by(Product.id)
    if for_update:
        # 排他锁避免超卖
        stmt=stmt.with_for_update()
    # 数据库查询 转成字典 方便后续查询
    products={p.id:p for p in (await db.execute(stmt)).scalars().all()}
    items:list[OrderItemOut]=[]
    total=Decimal("0.00")
    # 查看商品状态等
    for pid,entry in entries:
        product=products.get(pid)
        # 查看状态
        if product is None or product.is_deleted ==1:
            raise BizError(ErrorCode.PRODUCT_NOT_FOUND,"商品已被删除",http_status=404)
        if product.status!= 1:
            raise BizError(ErrorCode.PRODUCT_OFF_SHELF,"商品已下架")
        quantity= entry["quantity"]
        # 库存校验
        if product.stock<quantity:
            raise BizError(
            ErrorCode.STOCK_NOT_ENOUGH,f"[{product.name}]库存不足"
        )
        # 计算初始总金额
        subtotal=q2(product.price*quantity)
        total += subtotal
        # 将商品添加进列表
        items.append(
            OrderItemOut(
                id=len(items),
                product_id=pid,
                product_name=product.name,
                product_image=product.main_image,
                price=product.price,
                quantity=quantity,
                subtotal=subtotal
            )
        )
        total=q2(total)

    now=datetime.now(timezone.utc).replace(tzinfo=None)
    # 查询用户没有使用的优惠券
    mine= await coupon_crud.list_for_user(db,user.id)
    # 筛选出能用的券
    usable=[uc for uc in mine if _usable(uc,total,now)]
    # 选出优惠力度最大的券
    usable.sort(key=lambda us:calc_coupon_discount(us.coupon,total),reverse=True)
    best_coupon_id=usable[0].id if usable else None

    # 没有手动选择默认优惠力度最大的券
    if coupon_id is UNSET:
        chosen=usable[0] if usable else None
        if for_update and chosen is not None:
            # 自动推荐走的是上面那份没有加锁的列表，两个并发请求可能同时挑中同一张券
            # 在行锁下再解析一次，后到的那个会读到status已变used->5006,而不是一券两单
            chosen=await _resolve_coupon(db,user.id,chosen.id,total,now,for_update=True)
    # 手动选择不使用
    elif coupon_id is None:
        chosen=None
    # 手动选择使用某一张券
    else:
        # 再次验证优惠券
        chosen=await _resolve_coupon(db,user.id,coupon_id,total,now,for_update=for_update)
    # 计算折扣金额
    discount_amount=calc_coupon_discount(chosen.coupon,total) if chosen else Decimal("0.00")
    # 计算运费
    freight_amount=calc_freight(total)
    # 计算总金额
    pay_amount= max(Decimal("0.00"),q2(total-discount_amount + freight_amount))

    return PricedCart(
        items=items,
        total_amount=total,
        freight_amount=freight_amount,
        discount_amount=discount_amount,
        pay_amount=pay_amount,
        user_coupon=chosen,
        available_coupons=usable,
        best_coupon_id=best_coupon_id,
        products=products
    )

async def preview(db:DbSession,redis,user:User,data:OrderPreviewIn)->OrderPreviewOut:

    if await address_crud.get_by_id(db,data.address_id,user.id) is None:
        raise BizError(ErrorCode.ADDRESS_NOT_FOUND,"收货地址不存在",http_status=404)

    # 用户是否选择优惠券
    coupon_id=data.coupon_id if "coupon_id" in data.model_fields_set else UNSET
    priced= await price_cart(db,redis,user,data.cart_item_ids,coupon_id,for_update=False)

    return OrderPreviewOut(
        items=priced.items,
        total_amount=priced.total_amount,
        discount_amount=priced.discount_amount,
        freight_amount=priced.freight_amount,
        pay_amount=priced.pay_amount,
        coupon_id=priced.user_coupon.id if priced.user_coupon else None,
        available_coupons=[UserCouponOut.model_validate(uc) for uc in priced.available_coupons],
        best_coupon_id=priced.best_coupon_id
    )

def _to_order_out(order:Order,username:str)->OrderOut:
    return OrderOut(
        id=order.id,
        order_no=order.order_no,
        status=order.status,
        user_id=order.user_id,
        username=username,
        total_amount=order.total_amount,
        discount_amount=order.discount_amount,
        freight_amount=order.freight_amount,
        pay_amount=order.pay_amount,
        remark=order.remark,
        address_snapshot=order.address_snapshot,
        items=[OrderItemOut.model_validate(i) for i in order.items],
        paid_at=order.paid_at,
        shipped_at=order.shipped_at,
        finished_at= order.finished_at,
        canceled_at=order.canceled_at,
        cancel_reason=order.cancel_reason,
        created_at=order.created_at,
        expires_at=order.expires_at

    )


async def create_order(db:DbSession,redis,user:User,data:CreateOrderIn)->OrderOut:
    """创建订单"""
    # 地址属于当前用户
    address=await address_crud.get_by_id(db,data.address_id,user.id)
    if address is None:
        raise BizError(ErrorCode.ADDRESS_NOT_FOUND,"收货地址不存在",http_status=404)
    # 用户是否选择优惠券
    coupon_id=data.coupon_id if "coupon_id"  in data.model_fields_set else UNSET
    priced =await price_cart(db,redis,user,data.cart_item_ids,coupon_id,for_update=True)
    # 下单时间
    now =datetime.now(timezone.utc).replace(tzinfo=None)
    # 赋值
    order=Order(
        order_no=gen_order_no(user.id),
        user_id=user.id,
        status="pending",
        total_amount=priced.total_amount,
        discount_amount=priced.discount_amount,
        freight_amount=priced.freight_amount,
        pay_amount=priced.pay_amount,
        user_coupon_id=priced.user_coupon.id if priced.user_coupon else None,
        address_snapshot={
            "receiver_name":address.receiver_name,
            "receiver_phone":address.receiver_phone,
            "province":address.province,
            "city":address.city,
            "district":address.district,
            "detail":address.detail
        },
        remark=data.remark,

    )
    # 添加
    db.add(order)
    try:
        # 预提交
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise BizError(ErrorCode.SYSTEM_BUSY,"下单冲突，请重试")
    # 订单列表快照
    for item in priced.items:
        db.add(OrderItem(
            order_id=order.id,
            product_id=item.product_id,
            product_name=item.product_name,
            product_image=item.product_image,
            price=item.price,
            quantity=item.quantity,
            subtotal=item.subtotal,
        ))
    # 从订单获取商品id 减少库存，增加销量
    for item in priced.items:
        product=priced.products[item.product_id]
        product.stock-=item.quantity
        product.sales+=item.quantity
    # 核销优惠券
    if priced.user_coupon is not None:
        priced.user_coupon.status="used"
        priced.user_coupon.order_id=order.id
        priced.user_coupon.used_at=now

    await db.commit()

    # 清除购物车中的已购商品
    try:
        await redis.hdel(cart_key(user.id),*[str(i.product_id)for i in priced.items])
    except Exception as exc:
        logger.warning("清购物车失败 user={} err={}",user.id,exc)

    loaded=await order_crud.get_with_items_and_user(db,order.id)
    if loaded is None:
        raise BizError(ErrorCode.INTERNAL,"订单创建成功但读取失败")
    row,username=loaded
    return _to_order_out(row,username)


async def _cancel_locked_order(
        db:DbSession,
        order:Order,
        *,
        reason:str,
        now:datetime
)->None:
    items=await order_crud.list_items_by_order_id(
        db,
        order.id
    )

    for item in items:
        product=await db.get(
            Product,
            item.product_id,
            with_for_update=True,
            populate_existing=True,
        )
        if product is not None:
            product.stock +=item.quantity
            product.sales=max(
                0,
                product.sales-item.quantity
            )

    if order.user_coupon_id is not None:
        uc=await db.get(
            UserCoupon,
            order.user_coupon_id,
            with_for_update=True,
            populate_existing=True
        )

        if (
            uc is not None
            and uc.status=="used"
            and uc.order_id==order.id
        ):
            uc.status="unused"
            uc.order_id=None
            uc.used_at=None

    order.status=OrderStatus.CANCELED.value
    order.cancel_reason=reason
    order.canceled_at=now

async def cancel_order(
        db:DbSession,
        user:User,
        order_no:str,
        reason:str|None=None,
)->OrderOut:
    order=await order_crud.get_for_update_by_order_no(
        db,
        order_no,
    )
    if order is None:
        raise BizError(
            ErrorCode.ORDER_NOT_FOUND,
            "订单不存在",
            http_status=404,
        )
    if order.user_id!=user.id:
        raise BizError(
            ErrorCode.ORDER_NOT_OWNED,
            "无权操作该订单",
            http_status=403,
        )
    if order.status ==OrderStatus.CANCELED.value:
        return await get_order_detail(
            db,
            user,
            order_no
        )

    ensure_transition(
        order.status,
        OrderStatus.CANCELED,
        "取消",
    )

    await _cancel_locked_order(
        db,
        order,
        reason=reason or "用户主动取消",
        now= datetime.now(timezone.utc).replace(tzinfo=None)
    )

    await db.commit()

    return await get_order_detail(
        db,
        user,
        order_no
    )

async def cancel_expired_order(
        db:DbSession,
        order_no:str,
        *,
        cutoff:datetime,
        now:datetime,
)->bool:
    order=await order_crud.get_for_update_by_order_no(
        db,
        order_no,
    )
    if (
        order is None
        or order.status!=OrderStatus.PENDING.value
        or order.created_at>cutoff
    ):
        return False

    await _cancel_locked_order(
        db,
        order,
        reason="超时未支付，系统自动取消",
        now=now
    )

    return True




async def list_orders(
        db:DbSession,
        user:User,
        *,
        status:str|None,
        page:int,
        size:int,
)->tuple[list[OrderOut],int]:
    rows,total=await order_crud.list_by_user(
        db,user.id,status=status,page=page,size=size
    )
    return [_to_order_out(order,username) for order,username in rows],total

async def get_order_detail(
        db:DbSession,
        user:User,
        order_no:str,
)->OrderOut:
    loaded=await order_crud.get_by_order_no(db,order_no)

    if loaded is None:
        raise BizError(
            ErrorCode.ORDER_NOT_FOUND,
            "订单不存在",
            http_status=404
        )
    order,username=loaded
    if order.user_id!=user.id:
        raise BizError(ErrorCode.ORDER_NOT_OWNED,
                       "无权查看该订单",
                       http_status=403,
        )

    return _to_order_out(order,username)


# 枚举订单状态
class OrderStatus(StrEnum):
    PENDING="pending"
    PAID="paid"
    SHIPPED="shipped"
    FINISHED="finished"
    CANCELED="canceled"

# 状态映射
STATUS_TEXT:dict[OrderStatus,str]={
    OrderStatus.PENDING:"待支付",
    OrderStatus.PAID:"已支付",
    OrderStatus.SHIPPED:"已发货",
    OrderStatus.FINISHED:"已完成",
    OrderStatus.CANCELED:"已取消"
}

# 状态流转规则矩阵
ALLOWED_TRANSITIONS:dict[OrderStatus,frozenset[OrderStatus]]={
    OrderStatus.PENDING:frozenset({OrderStatus.PAID, OrderStatus.CANCELED,}),
    OrderStatus.PAID:frozenset({OrderStatus.SHIPPED}),
    OrderStatus.SHIPPED:frozenset({OrderStatus.FINISHED}),
    OrderStatus.FINISHED:frozenset(),
    OrderStatus.CANCELED:frozenset(),
}

# 状态流转校验函数
def ensure_transition(
        current:str,
        target:OrderStatus,
        action:str,
)->None:
    cur=OrderStatus(current)

    if target not in ALLOWED_TRANSITIONS[cur]:
        raise BizError(
            ErrorCode.ORDER_STATUS_INVALID,
            f"订单当前状态为{STATUS_TEXT[cur]},不能{action}",
            http_status=400
        )


async def pay_order(
        db:DbSession,
        user:User,
        order_no:str,
        pay_channel:str="mock",
)->OrderOut:
    order=await order_crud.get_for_update_by_order_no(db,order_no)

    if order is None:
        raise BizError(
            ErrorCode.ORDER_NOT_FOUND,
            "订单不存在",
            http_status=404,
        )
    if order.user_id!=user.id:
        raise BizError(
            ErrorCode.ORDER_NOT_OWNED,
            "无权操作该订单",
            http_status=403
        )

    ensure_transition(order.status,OrderStatus.PAID,"已支付")

    order.status=OrderStatus.PAID.value
    order.pay_channel=pay_channel
    order.trade_no=gen_trade_no()
    order.paid_at=datetime.now(timezone.utc).replace(tzinfo=None)

    await db.commit()

    return await get_order_detail(db,user,order_no)


async def confirm_order(
        db:DbSession,
        user:User,
        order_no:str
)->OrderOut:
    order=await order_crud.get_for_update_by_order_no(db,order_no)

    if order is None:
        raise BizError(
            ErrorCode.ORDER_NOT_FOUND,
            "订单不存在",
            http_status=404
        )
    if order.user_id!=user.id:
        raise BizError(
            ErrorCode.ORDER_NOT_OWNED,
            "无权操作该订单",
            http_status=403
        )

    ensure_transition(order.status,OrderStatus.FINISHED,"确认收货")

    order.status=OrderStatus.FINISHED.value
    order.finished_at=datetime.now(timezone.utc).replace(tzinfo=None)

    await db.commit()
    return await get_order_detail(db,user,order_no)

async def list_admin_orders(
        db:DbSession,
        *,
        status:str|None,
        order_no:str|None,
        user_id:int|None,
        page:int,
        size:int,
)->tuple[list[OrderOut],int]:
    rows,total=await order_crud.list_admin(
        db,
        status=status,
        order_no=order_no,
        user_id=user_id,
        page=page,
        size=size,
    )
    items=[
        _to_order_out(order,username)
        for order,username in rows
    ]
    return items,total


async def ship_admin_order(
        db:DbSession,
        order_no:str,
)->OrderOut:
    order=await order_crud.get_for_update_by_order_no(db,order_no)

    if order is None:
        raise BizError(
            ErrorCode.ORDER_NOT_FOUND,
            "订单不存在",
            http_status=404,
        )
    ensure_transition(order.status,OrderStatus.SHIPPED,"发货")

    order.status=OrderStatus.SHIPPED.value
    order.shipped_at=datetime.now(timezone.utc).replace(tzinfo=None)

    await db.commit()

    loaded=await order_crud.get_with_items_and_user(db,order.id)

    if loaded is None:
        raise BizError(
            ErrorCode.INTERNAL,
            "订单发货成功但读取失败",
            http_status=500
        )
    row,username=loaded
    return _to_order_out(row,username)