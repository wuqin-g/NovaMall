from fastapi import APIRouter, Depends
from redis import RedisError
from asyncio import timeout
from redis.exceptions import RedisError

from app.core.logging import logger

from app.services import auth as auth_service
from app.core.deps import DbSession, RedisDep, get_access_payload, CurrentUser, ArqDep
from app.core.response import success
from app.schemas.user import RegisterRequest, LoginRequest, RefreshRequest, LogoutRequest, UserOut, LoginResult

router = APIRouter(prefix="/auth", tags=["认证"])

@router.post("/register",status_code=201)
async def register(data:RegisterRequest,db:DbSession,arq_pool:ArqDep):
    user =await auth_service.register(data,db)
    try:
        async with timeout(2.0):
            await arq_pool.enqueue_job(
                "send_verification_email",
                user.id,
                _job_id=f"verify-email:{user.id}",
            )
    except (RedisError,TimeoutError) as exc:
        logger.warning(
            "注册成功，但验证邮箱任务入队失败 user_id={} error={}",
            user.id,
            type(exc).__name__,
        )
    return success(data=user,message="注册成功")

@router.post("/login")
async def login(data:LoginRequest,db:DbSession,redis:RedisDep):
    return success(data=await auth_service.login(db,redis,data),message="登录成功")

@router.post("/refresh")
async def refresh(data:RefreshRequest,db:DbSession,redis:RedisDep):
    return success(data=await auth_service.refresh(db,redis,data.refresh_token))

@router.post("/logout")
async def logout(
        data:LogoutRequest,
        redis:RedisDep,
        user:CurrentUser,
        payload:dict=Depends(get_access_payload)
):
    await auth_service.logout(redis,user.id,payload,data.refresh_token)
    return success(message="已退出登录")

@router.get("/me")
async def me(user:CurrentUser):
    return success(data=UserOut.model_validate(user))





