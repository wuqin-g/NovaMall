import time
from uuid import uuid4
from loguru import logger
from app.core.logging import trace_id_var

# 中间件
class TraceIdMiddleware:
    def __init__(self,app):
        self.app=app
    # 调用中间件时会调用这个函数
    async def __call__(self, scope,receive,send):
        # 判断是否为 http 请求
        if scope["type"]!="http":
            await self.app(scope,receive,send)
            return
        # 将列表转为字典
        headers=dict(scope["headers"])
        # 获取请求头“x-request-id" 转成str类型
        incoming=headers.get(b"x-request-id",b"").decode()
        # 没有trace_id 就生成一个
        trace_id=incoming or uuid4().hex[:12]
        # 设置 ContextVar，并保存 token，用于之后 reset 恢复原值
        token=trace_id_var.set(trace_id)   # 进入请求时设置

        status={"code":0}
        # message 表示一个ASGI事件，例如 HTTP 响应开始
        async def send_wrapper(message):
            # 拦截状态为 http.response.start 的事件
            if message["type"]=="http.response.start":
                # 读取状态码赋值给status
                status["code"]=message["status"]
                # 将 trace_id 编码后追加到响应头 x-request-id
                message["headers"].append((b"x-request-id",trace_id.encode()))
            # 调用原始的 send 函数，将消息发送出去。
            await send(message)
        # 计时
        start=time.perf_counter()
        try:
            # 调用下游 ASGI 应用，并传入包装后的 send。
            await self.app(scope,receive,send_wrapper)
        finally:
            cost_ms=(time.perf_counter()-start)*1000
            # 日志格式
            logger.info(
                "{}{}->{}{:.1f}ms",
                scope["method"],
                scope["path"],
                status["code"],
                cost_ms
            )
            # 将变量恢复
            trace_id_var.reset(token)
