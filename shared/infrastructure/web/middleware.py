"""Pure ASGI request context: cancellation-safe reset and no request body logging."""

import re
import time

from shared.common.util.ids import new_trace_id
from shared.infrastructure.observability.context import request_id_context
from shared.infrastructure.observability.logging import get_logger

logger = get_logger(__name__)


class RequestContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        raw = next(
            (v.decode("latin1") for k, v in scope.get("headers", []) if k == b"x-request-id"), ""
        )
        request_id = raw if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", raw) else new_trace_id()
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_context.set(request_id)
        start = time.perf_counter()

        async def traced_send(message):
            if message["type"] == "http.response.start":
                message["headers"] = [
                    (k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"
                ]
                message["headers"].append((b"x-request-id", request_id.encode("ascii")))
            await send(message)

        try:
            await self.app(scope, receive, traced_send)
        finally:
            logger.info(
                "http_request",
                extra={"duration_ms": round((time.perf_counter() - start) * 1000, 2)},
            )
            request_id_context.reset(token)
