from datetime import datetime, timezone

from pydantic import EmailStr
from sqlalchemy import func,or_,select

from app.core.deps import DbSession
from app.models import User



# 根据名称获取用户信息
async def get_by_username(db:DbSession,username:str)->User|None:
    query=select(User).where(User.username==username)
    result=await db.execute(query)
    return result.scalar_one_or_none()



# 根据邮箱获取用户信息
async def get_by_email(db: DbSession, email: EmailStr, *, exclude_id: int | None = None) -> User | None:
    query = select(User).where(User.email == email)
    if exclude_id is not None:
        query = query.where(User.id != exclude_id)
    return (await db.execute(query)).scalar_one_or_none()

# 根据id获取用户信息
async def get_by_id(db:DbSession,user_id:int)->User|None:
    query=select(User).where(User.id==user_id)
    result=await db.execute(query)
    return result.scalar_one_or_none()


# 注册用户
async def create(db:DbSession,username:str,email:EmailStr,password_hash:str,nickname:str|None)->User:
    user=User(username=username,email=email,password_hash=password_hash,nickname=nickname)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user



# 更新最后一次登录的时间
async def touch_last_login(db:DbSession,user:User)->None:
    db_user:User=await db.get(User,user.id)
    db_user.last_login_at=datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(db_user)


async def list_admin(
        db:DbSession,
        *,
        page:int,
        size:int,
        keyword:str|None,
        status:int|None,
        role:str|None
)->tuple[list[User],int]:
    filters=[]

    if keyword:
        escaped=(
            keyword
            .replace("\\","\\\\")
            .replace("%",r"\%")
            .replace("_",r"\_")
        )
        pattern=f"%{escaped}%"
        filters.append(
            or_(
                User.username.like(pattern,escape="\\"),
                User.email.like(pattern,escape="\\"),
                User.nickname.like(pattern,escape="\\"),
            )
        )
    if status is not None:
        filters.append(User.status==status)
    if role is not None:
        filters.append(User.role==role)

    count_stmt=select(func.count()).select_from(User).where(*filters)
    total=(await db.execute(count_stmt)).scalar_one()

    stmt=(
        select(User)
        .where(*filters)
        .order_by(User.id.desc())
        .offset((page-1)*size)
        .limit(size)
    )
    items=list((await db.execute(stmt)).scalars().all())
    return items,total


async def get_for_status_update(db:DbSession,user_id:int)->list[User]:
    stmt=(
        select(User)
        .where(or_(User.role=="admin",User.id==user_id))
        .order_by(User.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return list((await db.execute(stmt)).scalars().all())













