"""Safe text/JSON formatters; configure only our own handler, once."""

import json
import logging
import re
import sys
import traceback

from shared.infrastructure.observability.context import get_request_id

_SECRETS: tuple[str, ...] = ()


def _sanitize(value: str) -> str:
    for secret in _SECRETS:
        if secret:
            value = value.replace(secret, "[REDACTED]")
    value = re.sub(r"(?i)Bearer\s+\S+", "Bearer [REDACTED]", value)
    value = re.sub(r"(?i)([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^@\s/]+@", r"\1[REDACTED]@", value)
    value = re.sub(
        r"(?i)((?:password|api_key|token|secret|authorization)[\"']?\s*[:=]\s*[\"']?)[^,\s\"'}]+",
        r"\1[REDACTED]",
        value,
    )
    value = re.sub(r"\bsk-[A-Za-z0-9_-]+", "[REDACTED]", value)
    return value


class SafeFormatter(logging.Formatter):
    def formatException(self, exc_info):
        # Preserve useful stack locations, omit exception text and source lines containing user data.
        frames = traceback.extract_tb(exc_info[2])
        return (
            "\n".join(f"{f.filename}:{f.lineno} in {f.name}" for f in frames)
            + "\n"
            + exc_info[0].__name__
        )

    def format(self, record):
        record.request_id = getattr(record, "request_id", None) or get_request_id() or "-"
        return _sanitize(super().format(record))


class JsonFormatter(SafeFormatter):
    def format(self, record):
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "request_id": getattr(record, "request_id", None) or get_request_id(),
        }
        for key in (
            "duration_ms",
            "source",
            "model",
            "success",
            "retries",
            "prompt_tokens",
            "completion_tokens",
            "total_tokens",
        ):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        # Sanitize field strings before JSON encoding to preserve valid JSON.
        payload = {k: _sanitize(v) if isinstance(v, str) else v for k, v in payload.items()}
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level="INFO", fmt="text", *, secrets=()):
    global _SECRETS
    _SECRETS = tuple(secrets)
    root = logging.getLogger()
    handler = next((h for h in root.handlers if getattr(h, "_mbz_handler", False)), None)
    if handler is None:
        handler = logging.StreamHandler(sys.stdout)
        handler._mbz_handler = True
        root.addHandler(handler)
    handler.setFormatter(
        JsonFormatter()
        if fmt == "json"
        else SafeFormatter(
            "%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s"
        )
    )
    root.setLevel(level)
    for noisy in ("openai", "httpcore", "httpx", "sqlalchemy.engine", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name):
    return logging.getLogger(name)
