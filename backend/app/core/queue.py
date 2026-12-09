from uuid import uuid4

from arq.connections import ArqRedis,RedisSettings
from arq.constants import job_key_prefix
from arq.jobs import serialize_job
from arq.utils import timestamp_ms
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError,ResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError

from app.core.config import settings
from app.core.exceptions import BizError,ErrorCode
from app.core.logging import logger
from app.core.redis import seckill_stock_key, seckill_users_key

SECKILL_ENQUEUE_LUA="""
local stock_key,users_key,job_key,queue_key,receipt_key=unpack(KEYS)
local user_id,ttl_ms,payload,job_id,score=unpack(ARGV)

if redis.call('SISMEMBER',users_key,user_id)==1 then
    if redis.call('EXISTS',receipt_key)==1 then
        return 1
    end
    return -1
end
if tonumber(redis.call('GET',stock_key)or '0')<=0 then
    return 0
end

redis.call('DECR',stock_key)
local marked,saved_job,saved_receipt=false,false,false
local ok,err=pcall(function()
    redis.call('SADD',users_key,user_id)
    marked=true
    redis.call('PSETEX',job_key,ttl_ms,payload)
    saved_job=true
    redis.call('PSETEX',receipt_key,ttl_ms,job_id)
    saved_receipt=true
    redis.call('ZADD',queue_key,score,job_id)
end)

if not ok then
    if saved_receipt then redis.call('DEL',receipt_key)end
    if saved_job then redis.call('DEL',job_key)end
    if marked then redis.call('SREM',users_key,user_id)end
    redis.call('INCR',stock_key)
    return redis.error_reply('ERR seckill enqueue failed:'..tostring(err))
end 
return 1
"""


def get_arq_redis_settings()->RedisSettings:
    return RedisSettings(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        password=settings.REDIS_PASSWORD or None,
        database=settings.REDIS_DB,
    )

async def enqueue_seckill_order(
        pool:ArqRedis,
        activity_id:int,
        user_id:int,
        **kwargs,
)->int:
    job_id=uuid4().hex
    now_ms=timestamp_ms()
    receipt_key=f"seckill:receipt:{activity_id}:{user_id}"
    payload=serialize_job(
        "create_seckill_order",
        (),
        {
            "activity_id":activity_id,
            "user_id":user_id,
            **kwargs,
        },
        None,
        now_ms,
        serializer=pool.job_serializer,
    )

    try:
        return int(await pool.eval(
            SECKILL_ENQUEUE_LUA,
            5,
            seckill_stock_key(activity_id),
            seckill_users_key(activity_id),
            job_key_prefix+job_id,
            pool.default_queue_name,
            receipt_key,
            str(user_id),
            pool.expires_extra_ms,
            payload,
            job_id,
            now_ms
        ))
    except (RedisConnectionError,RedisTimeoutError) as exc:
        logger.warning(
            "秒杀入队回包异常 activity={} user={} job={}",
            activity_id,user_id,job_id
        )
        try:
            receipt=await pool.get(receipt_key)
        except RedisError:
            receipt=None

        if receipt in (job_id,job_id.encode("ascii")):
            return 1

        raise BizError(
            ErrorCode.SYSTEM_BUSY,
            "秒杀提交结果待确认，请稍后重试",
            http_status=503,
        )from exc
    except ResponseError as exc:
        logger.exception(
            "秒杀入队命令报错 activity={},user={},job={}",
            activity_id,user_id,job_id,
        )
        raise BizError(
            ErrorCode.SYSTEM_BUSY,
            "秒杀服务暂不可用，请稍后重试",
            http_status=503,
        )from exc



