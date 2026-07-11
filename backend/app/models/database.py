"""
数据库连接管理
使用 SQLAlchemy 异步引擎 + SQLite
"""
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)
from sqlalchemy.orm import DeclarativeBase
from loguru import logger

from app.config import settings


# 异步引擎
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
)

# 异步会话工厂
async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """ORM 基类"""
    pass


async def get_db() -> AsyncSession:
    """FastAPI 依赖注入：获取数据库会话"""
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """初始化数据库（创建所有表，并自动迁移缺失的列）"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # 自动迁移：检测已有表是否缺少 ORM 中定义的列，自动补上
        await conn.run_sync(_auto_migrate_columns)
    logger.info("数据库初始化完成")


def _auto_migrate_columns(connection):
    """检测已有表的列与 ORM 定义的差异，自动 ALTER TABLE 补齐缺失列"""
    from sqlalchemy import inspect, text

    inspector = inspect(connection)
    existing_tables = set(inspector.get_table_names())
    migrated = False

    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue  # 新表已由 create_all 创建

        # 获取已有列名
        existing_columns = {col["name"] for col in inspector.get_columns(table.name)}

        # 获取 ORM 定义的列名
        orm_columns = {col.name for col in table.columns}

        # 找出缺失的列并补齐
        missing = orm_columns - existing_columns
        for col_name in missing:
            col = table.columns[col_name]
            col_type = col.type.compile(dialect=connection.dialect)
            default = "DEFAULT ''" if hasattr(col.default, "arg") and col.default.arg == "" else ""
            sql = f'ALTER TABLE "{table.name}" ADD COLUMN "{col_name}" {col_type} {default}'.strip()
            logger.info(f"自动迁移: {sql}")
            connection.execute(text(sql))
            migrated = True

    if migrated:
        logger.info("数据库列迁移完成")


async def close_db():
    """关闭数据库连接"""
    await engine.dispose()
    logger.info("数据库连接已关闭")
