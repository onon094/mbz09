"""系统配置 / token 用量：只读项字段完整性与按天聚合口径。"""

from __future__ import annotations

import pytest

from contexts.admin_console.application.authorize import PERM_CONFIG_READ, PERM_MONITOR_READ
from contexts.admin_console.application.runtime import GetRuntimeConfig, TokenUsage
from contexts.admin_console.domain.error import InvalidFilterError, PermissionDeniedError


class _Store:
    def __init__(self, items=None) -> None:
        self._items = items or {}

    def items(self) -> dict:
        return dict(self._items)


class _Settings:
    platform_api_base_url = "https://platform.test"
    llm_model = "unit-model"
    embedding_model = "unit-embedding"
    milvus_uri = "http://milvus.test:19530"
    access_token_expire_minutes = 30
    api_prefix = "/api/v1"
    admin_max_upload_bytes = 10485760


def test_readonly_items_all_carry_env_key():
    # 前端「环境变量」列会调 key.toUpperCase()；少一个 key 就整页白屏。
    view = GetRuntimeConfig(_Store(), _Settings(), "data/admin_runtime.json").view()

    assert view["readonly"], "只读配置不应为空"
    for item in view["readonly"]:
        assert item["key"], item
        assert item["key"] == item["key"].upper()

    keys = {item["key"] for item in view["readonly"]}
    assert {"LLM_MODEL", "EMBEDDING_MODEL", "API_PREFIX"} <= keys


def test_milvus_uri_is_masked_but_key_visible():
    view = GetRuntimeConfig(_Store(), _Settings(), "x.json").view()
    milvus = next(item for item in view["readonly"] if item["key"] == "MILVUS_URI")

    assert milvus["secret"] is True
    assert "19530" not in milvus["value"]


def test_readonly_items_described_and_editable_defaults_filled():
    # 新后台「系统配置」页读 description、并把 editable.value 作为数字输入初值；
    # 缺说明会空一列，缺默认值会被前端 Number(null)=0 送进后端范围校验。
    view = GetRuntimeConfig(_Store(), _Settings(), "x.json").view()

    assert all(item["description"] for item in view["readonly"])
    values = {item["key"]: item["value"] for item in view["editable"]}
    assert values["admin.max_upload_bytes"] == 10485760
    assert isinstance(values["admin.rebuild_timeout_s"], int)


def test_admin_config_merges_runtime_overrides(monkeypatch, tmp_path):
    from contexts.admin_console.infrastructure.runtime_store import STORE
    from contexts.admin_console.interface.dependencies import get_admin_config

    monkeypatch.setattr(STORE, "_path", tmp_path / "runtime.json")
    monkeypatch.setattr(STORE, "_data", None)
    STORE.set_items(
        {
            "admin.max_upload_bytes": 2048,
            "admin.rebuild_timeout_s": 15,
        }
    )

    config = get_admin_config()

    assert config.max_upload_bytes == 2048
    assert config.rebuild_timeout_s == 15


class _UsageRepo:
    def __init__(self, rows=None, *, error: Exception | None = None) -> None:
        self._rows = rows or []
        self._error = error
        self.calls: list[int] = []

    async def daily_totals(self, *, days: int, today=None):
        self.calls.append(days)
        if self._error is not None:
            raise self._error
        return self._rows


async def test_token_usage_returns_daily_rows():
    rows = [
        {"date": "2026-12-13", "tokens": 900, "calls": 3},
        {"date": "2026-12-14", "tokens": 1073, "calls": 2},
    ]
    repo = _UsageRepo(rows)

    result = await TokenUsage(repo).execute(granted=frozenset({PERM_MONITOR_READ}), days=7)

    assert result["available"] is True
    assert result["reason"] is None
    assert result["data"] == rows
    assert repo.calls == [7]


async def test_token_usage_reports_missing_table_instead_of_zero():
    # 迁移没跑时如实说不可读，不能用空数组假装「零消耗」。
    result = await TokenUsage(_UsageRepo(error=RuntimeError("no such table"))).execute(
        granted=frozenset({PERM_MONITOR_READ}), days=7
    )

    assert result["available"] is False
    assert "alembic" in (result["reason"] or "")
    assert result["data"] == []


@pytest.mark.parametrize("days", [0, 91, -1])
async def test_token_usage_rejects_out_of_range_days(days):
    with pytest.raises(InvalidFilterError):
        await TokenUsage(_UsageRepo()).execute(
            granted=frozenset({PERM_MONITOR_READ}), days=days
        )


async def test_token_usage_requires_permission():
    with pytest.raises(PermissionDeniedError):
        await TokenUsage(_UsageRepo()).execute(granted=frozenset({"admin:question:read"}))


async def test_runtime_config_requires_read_permission():
    use_case = GetRuntimeConfig(_Store(), _Settings(), "x.json")

    with pytest.raises(PermissionDeniedError):
        await use_case.execute(granted=frozenset({"admin:question:read"}))

    view = await use_case.execute(granted=frozenset({PERM_CONFIG_READ}))
    assert view["override_file"] == "x.json"
