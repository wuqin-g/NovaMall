from fastapi import APIRouter


from app.core.deps import DbSession, RedisDep, CurrentUser
from app.core.response import success
from app.schemas.cart import CartAddIn, CartUpdateIn, CartSelectAllIn
from app.services import cart as cart_service


router=APIRouter(prefix="/cart",tags=["购物车"])

@router.get("")
async def get_cart(db:DbSession,redis:RedisDep,user:CurrentUser):
    return success(data=await cart_service.get_cart(db,redis,user.id))

@router.post("/items",status_code=201)
async def add_item(data:CartAddIn,db:DbSession,redis:RedisDep,user:CurrentUser):
    return success(message="已加入购物车",
                   data=await cart_service.add_item(db,redis,user.id,data.product_id,data.quantity))

@router.put("/items/{product_id}")
async def update_item(product_id:int,data:CartUpdateIn,db:DbSession,redis:RedisDep,user:CurrentUser):
    return success(data=await cart_service.update_item(db,redis,user.id,product_id,data))

@router.delete("/items/{product_id}")
async def remove_item(product_id:int,db:DbSession,redis:RedisDep,user:CurrentUser):
    return success(message="已移出购物车",
                   data=await cart_service.remove_item(db,redis,user.id,product_id))

@router.delete("")
async def clear_cart(db:DbSession,redis:RedisDep,user:CurrentUser):
    return success(message="购物车已清空",data=await cart_service.clear_cart(db,redis,user.id))

@router.put("/select-all")
async def select_all(data:CartSelectAllIn,db:DbSession,redis:RedisDep,user:CurrentUser):
    return success(data=await cart_service.select_all(db,redis,user.id,data.selected))





















