"""领域异常 → 沿用 shared 的统一错误契约。

docs/api-contract.md §2：code 为字符串枚举，前端据此分支。
"""

from __future__ import annotations

from shared.common.exception.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    UpstreamError,
)
from shared.common.exception.errors import (
    NotFoundError as NotFoundHttp,
)
from shared.common.exception.errors import (
    ValidationError as ValidationHttp,
)

from ..domain.error import (
    DocumentBusyError,
    FaqVectorRebuildError,
    IndexingUnavailableError,
    InvalidFilterError,
    InvalidFollowUpError,
    InvalidLeadStatusError,
    LeadWriteUnavailableError,
    NotFoundError,
    PermissionDeniedError,
    TeachingKbUnavailableError,
    UploadRejectedError,
    UserInUseError,
)


def translate(exc: Exception) -> AppError:
    """把领域异常翻译成 shared 的 HTTP 异常。"""
    if isinstance(exc, PermissionDeniedError):
        return ForbiddenError(str(exc))
    if isinstance(exc, NotFoundError):
        return NotFoundHttp(str(exc))
    if isinstance(exc, DocumentBusyError):
        return ConflictError(str(exc))
    if isinstance(exc, UserInUseError):
        return ConflictError(str(exc))
    if isinstance(
        exc, InvalidFollowUpError | InvalidLeadStatusError | InvalidFilterError | UploadRejectedError
    ):
        return ValidationHttp(str(exc))
    if isinstance(
        exc,
        LeadWriteUnavailableError
        | IndexingUnavailableError
        | TeachingKbUnavailableError
        | FaqVectorRebuildError,
    ):
        return UpstreamError(str(exc))
    return AppError(str(exc))
