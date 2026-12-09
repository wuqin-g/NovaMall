from app.core.deps import DbSession
from app.core.exceptions import BizError, ErrorCode
from app.crud.address import  get_by_id
from app.crud.user import get_by_email
from app.models import User
from app.schemas.user import UserProfileOut, UserUpdateIn
from app.crud import address as address_crud
from app.schemas.address import AddressOut, AddressCreateIn, AddressUpdateIn

MAX_ADDRESS=20

async def get_profile(user:User)->UserProfileOut:
    return UserProfileOut.model_validate(user)



async def update_profile(db:DbSession,user:User,data:UserUpdateIn)->UserProfileOut:
    # 把pydantic转成dict  exclude_unset 忽略没有显示赋值的字段
    patch=data.model_dump(exclude_unset=True)
    if not patch:
        raise BizError(ErrorCode.VALIDATION,"至少传一个字段")
    # 改邮箱要查重，且排除自己
    new_email=patch.get("email")
    if new_email and new_email!=user.email:
        if await get_by_email(db,new_email,exclude_id=user.id):
            raise BizError(ErrorCode.EMAIL_TAKEN,"该邮箱已被注册")
    # 遍历所有键值对，然后赋值
    for field,value in patch.items():
        # 将更改的字段写入数据库
        setattr(user,field,value)
    await db.commit()
    return UserProfileOut.model_validate(user)



async def get_addresses(db:DbSession,user:User)->list[AddressOut]:
    rows=await address_crud.list_by_user(db,user.id)
    return [AddressOut.model_validate(a) for a in rows]


async def create_address(db:DbSession,user:User,data:AddressCreateIn)->AddressOut:
    # 查询地址数量
    count=await address_crud.count_by_user(db,user.id)
    if count>=MAX_ADDRESS:
        raise BizError(ErrorCode.VALIDATION,"收货地址最多20条")

    # 第一条地址强制默认
    is_default=1 if count==0 else(1 if data.is_default==1 else 0)

    # 先清理之前的默认地址
    if is_default==1:
        await address_crud.clear_default(db,user.id)

    # 把pydantic转成dict 过滤掉is_default字段
    fields=data.model_dump(exclude={"is_default"})
    address=await  address_crud.create(db,user_id=user.id,is_default=is_default,**fields)
    return AddressOut.model_validate(address)


async def update_address(db:DbSession,user:User,address_id:int,data:AddressUpdateIn)->AddressOut:
    patch=data.model_dump(exclude_unset=True)
    if not patch:
        raise BizError(ErrorCode.VALIDATION,"至少传一个字段")

    # 越权防线
    address=await  address_crud.get_by_id(db,address_id,user.id)
    if address is None:
        raise BizError(ErrorCode.ADDRESS_NOT_FOUND,"收货地址不存在",http_status=404)

    # 传1才处理，传0直接忽略
    if patch.get("is_default")==1:
        await address_crud.clear_default(db,user.id)
        address.is_default=1

    for field,value in patch.items():
        # 如果is_default为0就跳过
        if field=="is_default":
            continue
        setattr(address,field,value)
    await db.commit()
    await db.refresh(address)
    return AddressOut.model_validate(address)

async def delete_address(db:DbSession,user:User,address_id:int)->None:
    # 越权防线
    address = await get_by_id(db,address_id,user.id)
    if address is None:
        raise BizError(ErrorCode.ADDRESS_NOT_FOUND, "收货地址不存在", http_status=404)

    was_default= address.is_default==1
    await address_crud.remove(db,address)
    # 如果删除的是默认地址 根据地址id重新设置一个地址
    if was_default:
        fallback=await address_crud.get_latest(db,user.id)
        if fallback is not None:
            fallback.is_default=1
    await db.commit()









