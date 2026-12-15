import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.session import check_database, create_engine, transaction


async def test_sqlite_transaction_and_foreign_keys(tmp_path):
    engine = create_engine(
        Settings(_env_file=None, database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    )
    try:
        assert await check_database(engine)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            assert await session.scalar(text("PRAGMA foreign_keys")) == 1
            await session.execute(text("CREATE TABLE shared_test (id INTEGER PRIMARY KEY)"))
            await session.commit()
            async with transaction(session):
                await session.execute(text("INSERT INTO shared_test VALUES (1)"))
            with pytest.raises(RuntimeError):
                async with transaction(session):
                    await session.execute(text("INSERT INTO shared_test VALUES (2)"))
                    raise RuntimeError("rollback")
        async with factory() as other:
            assert await other.scalar(text("SELECT count(*) FROM shared_test")) == 1
        # v0.6 的 11 张核心表 + sales_faq（v0.7）+ llm_token_usage（迁移 0004）
        # + practice_quota_reset（后台重置每日次数的标记，迁移 0005）
        assert len(Base.metadata.tables) == 14
    finally:
        await engine.dispose()


async def test_sessions_are_distinct():
    engine = create_engine(Settings(_env_file=None, database_url="sqlite+aiosqlite:///:memory:"))
    factory = async_sessionmaker(engine)
    async with factory() as a, factory() as b:
        assert a is not b
    await engine.dispose()


async def test_dependency_session_cleanup_and_rollback(monkeypatch):
    from unittest.mock import AsyncMock

    import shared.infrastructure.db.session as module

    session = AsyncMock()
    context = AsyncMock()
    context.__aenter__.return_value = session
    monkeypatch.setattr(module, "SessionLocal", lambda: context)
    generator = module.get_db()
    assert await anext(generator) is session
    with pytest.raises(RuntimeError):
        await generator.athrow(RuntimeError("failure"))
    session.rollback.assert_awaited_once()
    context.__aexit__.assert_awaited_once()


async def test_database_unavailable(tmp_path):
    blocked = tmp_path / "blocked.sqlite3"
    blocked.mkdir()
    engine = create_engine(Settings(_env_file=None, database_url=f"sqlite+aiosqlite:///{blocked}"))
    try:
        assert not await check_database(engine)
    finally:
        await engine.dispose()
