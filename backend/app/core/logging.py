from contextvars import ContextVar
from loguru import logger
import sys
from app.core.config import settings

# 上下文局部变量
trace_id_var:ContextVar[str]=ContextVar("trace_id",default="-")

def _inject_trace_id(record:dict):
    """
    loguru的patcher:每条日志记录都会经过这里，补上trace_id
    """
    record["extra"]["trace_id"]=trace_id_var.get()


def setup_logging():
    logger.remove()         # 去掉loguru的默认handler
    logger.configure(patcher=_inject_trace_id) # 注册注入器
    logger.add(
        sys.stdout,
        level=settings.LOG_LEVEL,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green>|"
            "<level>{level:<8}</level>|"
            "<cyan>{extra[trace_id]}</cyan>|"
            "<level>{message}</level>"
        ),
        enqueue=True,      # 多进程/多协程下安全
        backtrace=settings.DEBUG, # 开发期展开堆栈，生产关掉
        diagnose=settings.DEBUG
    )


__all__=["logger","setup_logging","trace_id_var"]





