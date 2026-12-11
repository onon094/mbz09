"""统一异常定义：领域层/应用层只抛这些类型，由 api.handlers 转换。"""

from shared.common.exception.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    UpstreamError,
    ValidationError,
)

__all__ = [
    "AppError",
    "ConflictError",
    "ForbiddenError",
    "NotFoundError",
    "UnauthorizedError",
    "UpstreamError",
    "ValidationError",
]
