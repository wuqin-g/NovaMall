from fastapi import APIRouter
from app.core.deps import CurrentUser, DbSession
from app.core.response import success
from app.schemas.address import AddressCreateIn, AddressUpdateIn
from app.schemas.user import UserUpdateIn
from app.services import users as users_service

router=APIRouter(prefix="/users",tags=["用户"])


@router.get("/profile")
async def get_profile(user:CurrentUser):
    return success(data=await users_service.get_profile(user))


@router.put("/profile")
async def update_profile(db:DbSession,user:CurrentUser,data:UserUpdateIn):
    return success(message="保存成功",data=await users_service.update_profile(db,user,data))

@router.get("/addresses")
async def get_addresses(db:DbSession,user:CurrentUser):
    return success(data=await users_service.get_addresses(db, user))

@router.post("/addresses")
async def create_address(db:DbSession,user:CurrentUser,data:AddressCreateIn):
    return success(message="地址已保存",data=await users_service.create_address(db,user,data))


@router.put("/addresses/{id}")
async def update_address(id:int,db:DbSession,user:CurrentUser,data:AddressUpdateIn):
    return success(message="保存成功",data=await users_service.update_address(db,user,id,data))

@router.delete("/addresses/{id}")
async def delete_address(db:DbSession,user:CurrentUser,id:int):
    await users_service.delete_address(db,user,id)
    return success(message="地址已删除")







