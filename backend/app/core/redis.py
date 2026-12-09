from uuid import uuid4

import redis.asyncio as redis

from app.core.config import settings
from app.core.exceptions import BizError, ErrorCode


def get_redis_client():
    return redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        encoding="utf-8"
    )

# ----认证----
def refresh_token_key(user_id:int,jti:str):
    return f"auth:refresh:{user_id}:{jti}"

def token_blacklist_key(jti:str):
    return f"auth:blacklist:{jti}"

def login_fail_key(identifier:str):
    return f"auth:fail:{identifier}"

# ----缓存----
def product_detail_key(product_id:int):
    return f"product:detail:{product_id}"

def product_null_key(product_id:int):
    return f"product:null:{product_id}"

def category_tree_key()->str:
    return "category:tree"

# ----购物车----
# field 存 `product_id`，value 存 JSON
def cart_key(user_id:int):
    return f"cart:{user_id}"

# ----锁----
def stock_lock_key(product_id:int):
    return f"lock:stock:{product_id}"

# ----限流----
def rate_limit_key(scope:str,identifier:str):
    return f"limit:{scope}:{identifier}"
# ----秒杀----
def seckill_stock_key(activity_id:int):
    return f"seckill:stock:{activity_id}"

def seckill_users_key(activity_id:int):
    return f"seckill:users:{activity_id}"


def coupon_lock_key(coupon_id:int)->str:
    return f"lock:coupon:{coupon_id}"


async def acquire_lock(client:redis.Redis,key:str,*,ttl:int)->str|None:
    token=uuid4().hex
    acquired=await client.set(key,token,nx=True,ex=ttl)
    return token if acquired else None


async def release_lock(redis,key:str,value:str)->None:
    await redis.eval(
        "if redis.call('get',KEYS[1])==ARGV[1] then "
        "return redis.call('del',KEYS[1]) else return 0 end",
        1,
        key,
        value
    )


SECKILL_DEDUCT_LUA="""
if redis.call('SISMEMBER',KEYS[2],ARGV[1]) ==1 then
    return -1
end
local stock =tonumber(redis.call('GET',KEYS[1]) or '0')
if stock<=0 then
    return 0
end
redis.call('DECR',KEYS[1])
redis.call('SADD',KEYS[2],ARGV[1])
return 1
"""

SECKILL_REFUND_LUA="""
if redis.call('SREM',KEYS[2],ARGV[1])==1 then
    redis.call('INCR',KEYS[1])
    return 1
end
return 0
"""


MINUTE_LIMIT_LUA="""
local count=redis.call('INCR',KEYS[1])
if count==1 then
    redis.call('EXPIRE',KEYS[1],60)
end
return count
"""

async def check_minute_rate_limit(
        client:redis.Redis,
        key:str,
        *,
        limit:int,
        message:str="请求过于频繁，请稍后再试"
)->None:
    count=await client.eval(MINUTE_LIMIT_LUA,1,key)
    if int(count)>limit:
        raise BizError(ErrorCode.TOO_MANY_REQUESTS,message,http_status=429)


async def check_seckill_rate_limit(client:redis.Redis,user_id:int)->None:
    await check_minute_rate_limit(
        client,
        rate_limit_key("seckill",str(user_id)),
        limit=5,
        message="手速太快了，请稍后再试"
    )


async def refund_seckill_stock(
        redis,
        activity_id:int,
        user_id:int,
)->None:
    await redis.eval(
        SECKILL_REFUND_LUA,
        2,
        seckill_stock_key(activity_id),
        seckill_users_key(activity_id),
        str(user_id)
    )