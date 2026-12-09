
from app.core.deps import DbSession
from app.core.exceptions import BizError, ErrorCode
from app.core.response import paginate
from app.crud import user as user_crud
from app.models import User
from app.schemas.admin_user import AdminUserOut, UserStatusUpdateIn


async def list_users(
        db:DbSession,
        *,
        page:int,
        size:int,
        keyword:str|None,
        status:int|None,
        role:str|None,
)->dict:
    items,total=await user_crud.list_admin(
        db,
        page=page,
        size=size,
        keyword=keyword,
        status=status,
        role=role
    )
    out=[AdminUserOut.model_validate(item)for item in items]
    return paginate(out,total,page,size)



async def set_user_status(
        db:DbSession,
        admin:User,
        user_id:int,
        data:UserStatusUpdateIn,
)->AdminUserOut:
    rows=await user_crud.get_for_status_update(db,user_id)
    actor=next((user for user in rows if user.id==admin.id),None)
    if actor is None or actor.status!=1:
        raise BizError(
            ErrorCode.UNAUTHORIZED,
            "管理员账号已失效，请重新登录",
            http_status=401
        )
    if actor.role!="admin":
        raise BizError(ErrorCode.FORBIDDEN,"无权限",http_status=403)
    
    target=next((user for user in rows if user.id==user_id),None)

    if target is None:
        raise BizError(ErrorCode.USER_NOT_FOUND,"用户不存在",http_status=404)

    if target.id==admin.id and data.status==0:
        raise BizError(ErrorCode.VALIDATION,"不能禁用自己的账号",http_status=400)

    if target.role=="admin" and target.status==1 and data.status==0:
        active_admins=sum(user.role=="admin"and user.status==1 for user in rows)
        if active_admins<=1:
            raise BizError(
                ErrorCode.VALIDATION,
                "系统必须保留至少一个可用管理员",
                http_status=400,
            )
    target.status=data.status
    await db.flush()
    result=AdminUserOut.model_validate(target)
    await db.commit()
    return result


