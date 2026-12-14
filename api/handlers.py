"""Safe exception mapping, preserving the frozen HTTP response contract."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from shared.common.exception.errors import AppError
from shared.infrastructure.web.responses import error

logger = logging.getLogger(__name__)


def _response(request, status, code, message, details=None, headers=None):
    request_id = getattr(request.state, "request_id", None)
    safe_headers = dict(headers or {})
    if request_id:
        safe_headers["X-Request-Id"] = request_id
    result = JSONResponse(
        status_code=status,
        content=error(code, message, details=details, request_id=request_id),
        headers=safe_headers,
    )
    visitor = getattr(request.state, "anonymous_visitor_id", None)
    if visitor:
        result.set_cookie(
            "mbz_visitor_id",
            visitor,
            httponly=True,
            secure=request.url.scheme == "https",
            samesite="lax",
            max_age=86400,
        )
        result.headers["X-Visitor-Id"] = visitor
    return result


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        logger.warning("app_error code=%s", exc.code)
        # details must be explicitly safe, JSON-compatible metadata supplied by the caller.
        return _response(request, exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Strip raw input/ctx (can contain passwords, tokens or non-JSON exceptions).
        details = [
            {"loc": list(e["loc"]), "type": e["type"], "message": "参数格式无效"}
            for e in exc.errors()
        ]
        return _response(request, 422, "VALIDATION_ERROR", "请求参数校验失败", details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        # 之前这里不打日志，4xx 一旦来自框架内部（而非业务 AppError）就完全查不到线索
        logger.warning(
            "http_exception status=%s detail=%s path=%s",
            exc.status_code,
            exc.detail,
            request.url.path,
        )
        codes = {
            400: "APP_ERROR",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            422: "VALIDATION_ERROR",
            429: "RATE_LIMITED",
        }
        return _response(
            request,
            exc.status_code,
            codes.get(exc.status_code, "APP_ERROR"),
            "HTTP 请求处理失败",
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        logger.exception("unhandled_request_error")
        return _response(
            request, 500, "INTERNAL_ERROR", "服务内部错误，请联系管理员并提供 request_id"
        )
