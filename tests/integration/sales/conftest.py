"""sales 集成测试的公共 fixture：每个测试一个独立的临时 SQLite 库。"""

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base
from shared.infrastructure.db.session import create_engine


@pytest.fixture
async def sales_session_factory(tmp_path):
    """给每个测试建一个独立临时 SQLite，结束后释放连接。"""
    engine = create_engine(
        Settings(_env_file=None, database_url=f"sqlite+aiosqlite:///{tmp_path / 'sales.db'}")
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    await engine.dispose()
