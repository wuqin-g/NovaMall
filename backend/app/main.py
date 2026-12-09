from fastapi import FastAPI,Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
from starlette.staticfiles import StaticFiles

from app.api.v1.endpoints.health import liveness_router
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import BizError,ErrorCode
from app.core.logging import logger,trace_id_var
from app.core.redis import get_redis_client
from app.core.queue import get_arq_redis_settings



from contextlib import asynccontextmanager

from arq import create_pool



@asynccontextmanager
async def lifespan(app:FastAPI):
    app.state.arq_pool=await create_pool(get_arq_redis_settings())
    app.state.redis =  get_redis_client()
    try:
        yield
    finally:
        try:
            await app.state.arq_pool.aclose()
        finally:
            await app.state.redis.aclose()


app=FastAPI(lifespan=lifespan)

# 业务异常：可预期，返回真实状态码+业务code
# exception_handler 用来全局捕获指定类型异常，统一返回自定义响应
# 只要应用在任何地方抛出了 BizError（或其子类）异常，
# 不要去走默认的崩溃报错流程，请把那个异常交给下面这个函数来处理。
@app.exception_handler(BizError)
async def handle_biz_error(request:Request,exc:BizError):
    # 返回一个json格式的响应
    return JSONResponse(
        status_code=exc.http_status,
        content={"code":exc.code,"message":exc.message,"data":None}
    )

# 参数异常
@app.exception_handler(RequestValidationError)
async def handle_validation_error(request:Request,exc:RequestValidationError):
    # 把 Pydantic 的英文错误整理成人能看懂的
    details=[
        {"field":".".join(str(x)for x in e["loc"][1:]),"msg":e["msg"]}
        for e in exc.errors()
    ]
    # 前端只读 message，字段名必须拼进去，否则用户只看到「参数校验失败」
    first = details[0] if details else {"field": "", "msg": "参数校验失败"}
    message = f'{first["field"]}: {first["msg"]}' if first["field"] else first["msg"]
    return JSONResponse(
        status_code=422,
        content={
            "code":int(ErrorCode.VALIDATION),
            "message":message,
            "data":details
        }
    )

# 未捕获异常：不可预期，500，绝不泄露堆栈
@app.exception_handler(Exception)
async def handle_uncaught(request:Request,exc:Exception):
    # 日志里面有【完整堆栈】，用于排查
    logger.exception("unhandled error trace_id={} path={}",trace_id_var.get(),request.url.path)
    # 返回给客户端的【只有】笼统信息，绝不包含堆栈
    return JSONResponse(
        status_code=500,
        content={
            "code":int(ErrorCode.INTERNAL),
            "message":"服务器内部错误，请稍后重试",
            "data":None
        }
    )

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)

# 挂路由
app.include_router(api_router)
app.include_router(liveness_router)


app.mount(
    "/uploads",
    StaticFiles(
        directory=settings.UPLOAD_DIR,
        check_dir=False
    ),
    name="uploads"
)
