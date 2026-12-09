from arq import ArqRedis
from fastapi import APIRouter, Query, Body

from app.core.deps import DbSession, RedisDep, ArqDep, CurrentUser
from app.core.response import ApiResponse, success
from app.schemas.seckill import SeckillActivityOut, SeckillDetailOut, SeckillOrderOut, SeckillOrderIn
from app.services import seckill as seckill_service

router=APIRouter(prefix="/seckill",tags=["秒杀"])

@router.get(
    "/activities",
    response_model=ApiResponse[list[SeckillActivityOut]]
)
async def list_activities(
        db:DbSession,
        status:int|None=Query(None,ge=0,le=2)
):
    return success(
        data=await seckill_service.list_activities(db,status=status)
    )



@router.get(
    "/activities/{activity_id}",
    response_model=ApiResponse[SeckillDetailOut],
)
async def get_activity_detail(
        activity_id:int,
        db:DbSession,
        redis:RedisDep,
):
    return success(
        data=await seckill_service.get_detail(db,redis,activity_id)
    )

@router.post(
    "/activities/{activity_id}/order",
    response_model=ApiResponse[SeckillOrderOut],
)
async def order_activity(
        activity_id:int,
        db:DbSession,
        redis:RedisDep,
        arq_pool:ArqDep,
        user:CurrentUser,
        data:SeckillOrderIn|None=Body(default=None),
):
    result=await seckill_service.order_activity(
        db,
        redis,
        arq_pool,
        user,
        activity_id,
        data or SeckillOrderIn(),
    )
    return success(data=result,message=result.message)


