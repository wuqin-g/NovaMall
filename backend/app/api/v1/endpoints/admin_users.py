from typing import Literal
from fastapi import APIRouter,Depends,Query
from app.core.deps import require_admin, DbSession, CurrentUser
from app.core.response import ApiResponse,PageData, success
from app.schemas.admin_user import AdminUserOut, UserStatusUpdateIn
from app.services import admin_user as user_service

router=APIRouter(
    prefix="/admin/users",
    tags=["后台-用户"],
    dependencies=[Depends(require_admin)]
)


@router.get("",response_model=ApiResponse[PageData[AdminUserOut]])
async def list_users(
        db:DbSession,
        page:int=Query(1,ge=1),
        size:int=Query(20,ge=1,le=100),
        keyword:str|None=Query(None,max_length=50),
        status:int|None=Query(None,ge=0,le=1),
        role:Literal["user","admin"]|None=Query(None)
):
    return success(
        data=await user_service.list_users(
            db,
            page=page,
            size=size,
            keyword=keyword,
            status=status,
            role=role,
        )
    )



@router.put("/{user_id}/status",response_model=ApiResponse[AdminUserOut])
async def set_user_status(
        user_id:int,
        data:UserStatusUpdateIn,
        db:DbSession,
        admin:CurrentUser
):
    result=await user_service.set_user_status(db,admin,user_id,data)
    return success(data=result,message="已禁用"if data.status==0 else "已启用")





