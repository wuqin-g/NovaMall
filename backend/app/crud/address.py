from sqlalchemy import select, func, update

from app.core.deps import DbSession
from app.models import UserAddress, User
from app.schemas.address import AddressCreateIn, AddressOut


async def list_by_user(db:DbSession,user_id:int)->list[UserAddress]:
    """根据用户id查询用户地址"""
    stmt=(
        select(UserAddress)
        .where(UserAddress.user_id==user_id)
        .order_by(UserAddress.is_default.desc(),UserAddress.id.desc())
    )
    # 将查询到的数据转成列表
    return list((await db.execute(stmt)).scalars().all())

async def count_by_user(db:DbSession,user_id:int)->int:
    """根据用户id查询用户地址条数"""
    stmt=select(func.count()).select_from(UserAddress).where(UserAddress.user_id==user_id)
    return (await db.execute(stmt)).scalar_one()

async def clear_default(db:DbSession,user_id:int)->None:
    """根据用户id清空用户默认地址"""
    # 这里一个可以优化加个 UserAddress.is_default==1 然后再加个联合索引
    await db.execute(
        update(UserAddress).where(UserAddress.user_id==user_id).values(is_default=0)
    )

async def create(db:DbSession,**fields)->UserAddress:
    """解包传进来的dict,创造一个地址 """
    address=UserAddress(**fields)
    db.add(address)
    await db.commit()
    await db.refresh(address)
    return address

async def get_by_id(db:DbSession,address_id:int,user_id:int)->UserAddress|None:
    """根据地址ID和用户ID获取地址（用于防止越权查询）。"""
    stmt=(select(UserAddress)
          .where(UserAddress.id==address_id,UserAddress.user_id==user_id)
          )
    return (await db.execute(stmt)).scalar_one_or_none()

async def remove(db:DbSession,address:UserAddress)->None:
    """删除地址"""
    await  db.delete(address)

async def get_latest(db:DbSession,user_id:int)->UserAddress|None:
    """获取指定用户最新创建的收货地址。"""
    stmt=(
        select(UserAddress)
        .where(UserAddress.user_id==user_id)
        .order_by(UserAddress.id.desc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()












