"""模块私有配置测试：课程源默认值、限额开关与生产环境保护。"""

import pytest

from contexts.self_practice.infrastructure.settings import (
    COURSE_API_TOKEN_ENV,
    COURSE_MOCK_FALLBACK_ENV,
    COURSE_SOURCE_ENV,
    EXAM_EXPECTED_ITEM_COUNT_ENV,
    MOCK_COURSE_FILE_ENV,
    QUOTA_ENABLED_ENV,
    PracticeSettings,
)
from shared.infrastructure.config.settings import Settings

MANAGED_ENV = (
    QUOTA_ENABLED_ENV,
    COURSE_SOURCE_ENV,
    MOCK_COURSE_FILE_ENV,
    COURSE_MOCK_FALLBACK_ENV,
    COURSE_API_TOKEN_ENV,
    EXAM_EXPECTED_ITEM_COUNT_ENV,
)


@pytest.fixture(autouse=True)
def clean_module_env(monkeypatch):
    """清除本机可能存在的模块环境变量，保证测试可重复。"""
    for name in MANAGED_ENV:
        monkeypatch.delenv(name, raising=False)


def make_settings(app_env: str = "test") -> Settings:
    """构造最小公共 Settings。"""
    return Settings(
        _env_file=None,
        app_env=app_env,
        database_url="sqlite+aiosqlite:///:memory:",
    )


def test_dev_defaults_to_mock_source_and_quota_on():
    settings = PracticeSettings.from_shared(make_settings("dev"))
    assert settings.course_source == "mock"
    assert settings.quota_enabled is True
    assert settings.mock_fallback is True
    assert settings.exam_expected_item_count == 8
    assert settings.mock_course_file.name == "模拟题库数据.json"


def test_env_overrides_course_source_and_flags(monkeypatch, tmp_path):
    monkeypatch.setenv(COURSE_SOURCE_ENV, "http")
    monkeypatch.setenv(QUOTA_ENABLED_ENV, "false")
    monkeypatch.setenv(COURSE_MOCK_FALLBACK_ENV, "false")
    monkeypatch.setenv(MOCK_COURSE_FILE_ENV, str(tmp_path / "snapshot.json"))
    monkeypatch.setenv(EXAM_EXPECTED_ITEM_COUNT_ENV, "6")
    settings = PracticeSettings.from_shared(make_settings("test"))
    assert settings.course_source == "http"
    assert settings.quota_enabled is False
    assert settings.mock_fallback is False
    assert settings.mock_course_file == tmp_path / "snapshot.json"
    assert settings.exam_expected_item_count == 6


def test_invalid_values_are_rejected(monkeypatch):
    monkeypatch.setenv(COURSE_SOURCE_ENV, "ftp")
    with pytest.raises(ValueError):
        PracticeSettings.from_shared(make_settings())
    monkeypatch.setenv(COURSE_SOURCE_ENV, "mock")
    monkeypatch.setenv(QUOTA_ENABLED_ENV, "maybe")
    with pytest.raises(ValueError):
        PracticeSettings.from_shared(make_settings())
    monkeypatch.setenv(QUOTA_ENABLED_ENV, "true")
    monkeypatch.setenv(EXAM_EXPECTED_ITEM_COUNT_ENV, "0")
    with pytest.raises(ValueError):
        PracticeSettings.from_shared(make_settings())


def production_settings() -> Settings:
    """构造满足生产环境校验的 Settings。"""
    return Settings(
        _env_file=None,
        app_env="production",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key="Practice-Production-Key-0123456789",
    )


def test_production_defaults_to_http_and_forbids_quota_off(monkeypatch):
    assert PracticeSettings.from_shared(production_settings()).course_source == "http"
    monkeypatch.setenv(QUOTA_ENABLED_ENV, "false")
    with pytest.raises(ValueError):
        PracticeSettings.from_shared(production_settings())
