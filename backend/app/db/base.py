from datetime import datetime

from sqlalchemy import DateTime, MetaData, func, text
from sqlalchemy.dialects.mysql import BIGINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# 统一命名约定。
# 作用：让 Alembic 生成的索引/约束名字可预测，而不是 MySQL 随机给的。
# 没有它，downgrade(回滚） 时可能因为「找不到那个随机名字的约束」而失败。
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uk_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# DeclarativeBase ORM的父类
class Base(DeclarativeBase):
    #`MetaData` SQLAlchemy 的元数据注册表，用来集中存放所有表、字段、索引、外键、约束的定义信息。
    # Alembic 自动迁移就是读取这个 MetaData 识别表结构SQLAlchemy
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class PKMixin:
    """所有表的主键。BIGINT UNSIGNED，和 03-数据库设计.md 的 DDL 一致。"""
    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        primary_key=True,
        autoincrement=True,
    )


class TimestampMixin:
    # 创建时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    # 更新时间
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False,
        # text(...) 直接把原生 SQL 字符串交给数据库，MySQL 识别这个语法：插入给默认时间，本行任意字段更新自动刷新时间。
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )