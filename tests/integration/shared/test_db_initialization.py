"""只使用临时库，验证初始化不会覆盖数据或擅自采纳旧版结构。"""

import logging
import sqlite3

import pytest
from alembic import command
from alembic.config import Config

from shared.common.exception.errors import DatabaseError
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base
from shared.infrastructure.db.init_db import initialize_database


def test_initialization_upgrade_idempotent_and_schema_matches(tmp_path):
    path = tmp_path / "nested" / "app.db"
    settings = Settings(_env_file=None, database_url=f"sqlite:///{path}")
    handlers = list(logging.getLogger().handlers)
    initialize_database(settings)
    assert logging.getLogger().handlers == handlers
    with sqlite3.connect(path) as conn:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert tables == {"alembic_version", *Base.metadata.tables}
        conn.execute(
            "INSERT INTO sys_role(role_id, role_code, role_name) VALUES ('test-id','test','测试')"
        )
    initialize_database(settings)
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT role_name FROM sys_role").fetchone() == ("测试",)
    config = Config("alembic.ini")
    config.attributes["settings"] = settings
    config.attributes["configure_logger"] = False
    command.check(config)  # 确认已发布迁移与十张 ORM 没有差异。


def test_legacy_tables_refused_and_preserved(tmp_path):
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE faq(content TEXT)")
        conn.execute("INSERT INTO faq VALUES ('existing')")
    with pytest.raises(DatabaseError, match="未纳入迁移"):
        initialize_database(Settings(_env_file=None, database_url=f"sqlite:///{path}"))
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT content FROM faq").fetchone() == ("existing",)
        assert conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [
            ("faq",)
        ]


def test_empty_temporary_database_downgrade_upgrade(tmp_path):
    settings = Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'roundtrip.db'}")
    initialize_database(settings)
    config = Config("alembic.ini")
    config.attributes["settings"] = settings
    # 进程内迁移不应重配宿主日志，否则后面的模块无法记录模型异常。
    config.attributes["configure_logger"] = False
    handlers = list(logging.getLogger().handlers)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)
    assert logging.getLogger().handlers == handlers
