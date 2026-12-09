from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker
)
from app.core.config import settings

# 创建异步引擎   连接数据库
engine=create_async_engine(
    settings.DATABASE_URL,     # 数据库链接串
    pool_size=10,              # 连接池常驻连接数量
    max_overflow=20,           # 允许额外临时创建的最大连接
    pool_recycle=1800,         # 连接超过 30 分钟自动回收重建
    pool_pre_ping=True,        # 防止 “死连接”，
    pool_timeout=30,           # 从连接池获取连接的最大等待超时
    echo=False                 # 是否打印 SQL 日志
)

# 异步会话    对数据库进行操作
AsyncSessionLocal=async_sessionmaker(
    bind=engine,                # 绑定之前创建的异步数据库引擎
    class_=AsyncSession,        # 指定会话类型为异步会话

    # 默认 `True`：执行 `session.commit()` 之后，所有从数据库查出来的实体对象会过期。
    # 设置 False：commit 之后，实体对象不会过期，仍然可以直接读取属性，不用再查库。
    expire_on_commit=False,

    # 默认 True：执行查询操作前，自动 flush（把 pending 的新增 / 修改提交到数据库）。
    # False：不会自动 flush，必须手动调用 await session.flush () 才会把变更刷到数据库。
    autoflush=False
)


