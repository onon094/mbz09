import os
import sqlite3
import subprocess
import sys

from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db.session import create_engine


def test_alembic_ten_core_tables_upgrade(tmp_path):
    path = tmp_path / "migration.sqlite3"
    env = dict(
        os.environ,
        DATABASE_URL=f"sqlite+aiosqlite:///{path}",
        APP_ENV="test",
        REDIS_ENABLED="false",
        CACHE_BACKEND="memory",
        MEMORY_BACKEND="memory",
        PYTHONUTF8="1",
    )
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "alembic", "upgrade", "head"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    with sqlite3.connect(path) as connection:
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        from shared.infrastructure.db import Base

        assert {name for (name,) in tables} == {"alembic_version", *Base.metadata.tables}


async def test_mysql_driver_and_pool_without_network():
    engine = create_engine(
        Settings(
            _env_file=None,
            database_url="mysql+asyncmy://u:p@localhost/test",
            db_pool_size=3,
            db_max_overflow=4,
            db_pool_recycle=60,
        )
    )
    try:
        assert engine.url.drivername == "mysql+asyncmy"
        assert engine.pool.size() == 3
        assert engine.pool._max_overflow == 4
        assert engine.pool._recycle == 60
    finally:
        await engine.dispose()
