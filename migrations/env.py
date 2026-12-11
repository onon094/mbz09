"""Alembic 环境配置（异步引擎）。

用法：
    alembic revision --autogenerate -m "add users table"
    alembic upgrade head
"""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection

from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.db import models  # noqa: F401
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.session import create_engine

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

# 数据库地址统一从应用配置读取，避免 alembic.ini 与 .env 不一致
config.set_main_option(
    "sqlalchemy.url",
    (config.attributes.get("settings") or get_settings()).database_url.replace("%", "%%"),
)

# 全部集中模型在 shared.infrastructure.db.models 显式注册，不导入业务 Context。
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = create_engine(config.attributes.get("settings") or get_settings())
    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
