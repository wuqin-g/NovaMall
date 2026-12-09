import time

from fastapi.routing import APIRouter
from redis import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.deps import DbSession, RedisDep
from app.core.exceptions import BizError, ErrorCode
from app.core.response import success

liveness_router = APIRouter(tags=["健康检查"])
router=APIRouter(prefix="/health",tags=["健康检查"])

@liveness_router.get("/health")
async def health():
    return  {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV
        }


@router.get("/db")
async def health_db(db: DbSession):
    start = time.perf_counter()
    try:
        await db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise BizError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "数据库连接失败",
            http_status=500,
        )
    latency = int((time.perf_counter() - start) * 1000)
    return success(data={
        "status": "ok",
        "database": settings.MYSQL_DATABASE,
        "latency_ms": latency,
    })

@router.get("/redis")
async def health_redis(redis: RedisDep):
      start = time.perf_counter()
      try:
          await redis.ping()
      except RedisError:
          raise BizError(
              ErrorCode.DEPENDENCY_UNAVAILABLE,
              "Redis 连接失败",
              http_status=500,
          )
      latency = int((time.perf_counter() - start) * 1000)
      info = await redis.info("memory")
      return success(data={
          "status": "ok",
          "latency_ms": latency,
          "used_memory_human": info["used_memory_human"],
      })



