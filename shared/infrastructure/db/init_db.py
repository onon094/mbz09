"""通过现有 Alembic 初始化/升级，不用 create_all 覆盖已有结构。"""

import asyncio
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError

from shared.common.exception.errors import DatabaseError
from shared.infrastructure.config.settings import Settings, get_settings
from shared.infrastructure.db.session import create_engine


async def _check_unversioned(settings):
    engine = create_engine(settings)
    try:
        async with engine.connect() as connection:
            names = await connection.run_sync(lambda c: inspect(c).get_table_names())
        if names and "alembic_version" not in names:
            raise DatabaseError("已有未纳入迁移的表；请组长检查旧数据并制定迁移方案，未覆盖任何表")
    except SQLAlchemyError as exc:
        raise DatabaseError("无法连接数据库；请检查配置和服务状态") from exc
    finally:
        await engine.dispose()


def initialize_database(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    asyncio.run(_check_unversioned(settings))
    root = Path(__file__).resolve().parents[3]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    config.attributes["settings"] = settings
    # 程序内迁移不重置宿主日志，避免和应用 Handler 叠加或绕过脱敏。
    config.attributes["configure_logger"] = False
    try:
        command.upgrade(config, "head")
    except SQLAlchemyError as exc:
        raise DatabaseError("数据库迁移失败；请组长检查版本与结构") from exc


if __name__ == "__main__":
    try:
        initialize_database()
    except (DatabaseError, ValueError, OSError):
        print("数据库初始化失败；请检查配置、已有表和迁移版本，未输出连接信息。")
        raise SystemExit(1) from None
    print("数据库已迁移到最新版本；未创建业务种子数据。")
