"""Pure JSON, time and fingerprint helpers. No framework dependencies."""

import hashlib
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def in_timezone(value: datetime, zone: str = "Asia/Shanghai") -> datetime:
    if value.tzinfo is None:
        raise ValueError("Timezone-aware datetime required")
    return value.astimezone(ZoneInfo(zone))


def natural_day_bounds(day: date, zone: str = "Asia/Shanghai") -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, ZoneInfo(zone))
    return start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc)


def iso8601(value: datetime) -> str:
    return in_timezone(value, "UTC").isoformat().replace("+00:00", "Z")


def _json_default(value):
    if isinstance(value, datetime):
        return iso8601(value)
    if isinstance(value, date | UUID):
        return str(value)
    raise TypeError("Unsupported JSON value")


def json_dumps(value) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        default=_json_default,
        sort_keys=True,
        separators=(",", ":"),
    )


def json_loads(value: str):
    def reject(value):
        raise ValueError("Non-finite JSON number")

    return json.loads(value, parse_constant=reject)


def fingerprint(value) -> str:
    """Stable SHA256 for JSON-compatible data; callers choose their idempotency scope."""
    return hashlib.sha256(json_dumps(value).encode()).hexdigest()


def clean_text(value: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value).strip()


_SENSITIVE = {
    "password",
    "token",
    "access_token",
    "authorization",
    "api_key",
    "secret",
    "jwt_secret_key",
    "llm_api_key",
    "embedding_api_key",
    "rerank_api_key",
    "database_url",
    "redis_url",
    "milvus_token",
}


def redact(value):
    if isinstance(value, dict):
        return {
            k: "[REDACTED]" if str(k).lower() in _SENSITIVE else redact(v) for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact(v) for v in value]
    return value
