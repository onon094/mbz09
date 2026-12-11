from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from shared.common.util.data import (
    fingerprint,
    iso8601,
    json_dumps,
    json_loads,
    natural_day_bounds,
    redact,
)
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.web.responses import Envelope, Page, ok


def settings(**kwargs):
    return Settings(_env_file=None, **kwargs)


def test_defaults(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    s = settings()
    assert s.database_url.startswith("sqlite+aiosqlite")
    assert s.llm_model == ""
    assert not s.redis_enabled
    assert "dummy" not in repr(s)


def test_env_and_legacy(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("APP_NAME=file\nDEBUG=true\n")
    monkeypatch.setenv("APP_NAME", "environment")
    assert Settings(_env_file=env).app_name == "environment"
    assert Settings(_env_file=env).debug
    monkeypatch.setenv("APP_DEBUG", "false")
    monkeypatch.setenv("LLM_TIMEOUT", "4")
    assert not settings().debug
    assert settings().llm_timeout_seconds == 4
    assert settings(database_url="mysql://u:p@host/db").database_url.startswith("mysql+asyncmy")


def test_invalid_settings():
    for kw in (
        {"llm_temperature": -1},
        {"app_env": "prod"},
        {"cache_backend": "redis"},
        {"jwt_algorithm": "none"},
        {"llm_max_retries": 99},
    ):
        with pytest.raises(ValidationError):
            settings(**kw)


def test_time_json_and_envelope():
    start, end = natural_day_bounds(date(2026, 12, 10))
    assert start == datetime(2026, 12, 9, 16, tzinfo=timezone.utc)
    assert (end - start).total_seconds() == 86400
    assert iso8601(start).endswith("Z")
    with pytest.raises(ValueError):
        iso8601(datetime(2026, 1, 1))
    with pytest.raises(ValueError):
        json_dumps(float("nan"))
    with pytest.raises(ValueError):
        json_loads("NaN")
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})
    assert redact({"password": "secret"}) == {"password": "[REDACTED]"}
    assert Envelope[int](**ok(2)).data == 2
    assert Page[int](items=[], page=1, page_size=20, total=0).total == 0


def test_lightweight_config_aliases_and_environment(monkeypatch):
    monkeypatch.setenv("MILVUS_URI", "./data/test-vector.db")
    monkeypatch.setenv("COURSE_API_BASE_URL", "https://courses.test")
    settings = Settings(
        _env_file=None, app_env="development", database_url="sqlite:///./data/member.db"
    )
    assert settings.app_env == "dev"
    assert settings.milvus_uri == "./data/test-vector.db"
    assert settings.course_api_base_url == "https://courses.test"
    assert settings.database_url == "sqlite+aiosqlite:///./data/member.db"
