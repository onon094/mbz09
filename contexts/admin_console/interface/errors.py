"""领域异常 → 沿用 shared 的统一错误契约。

docs/api-contract.md §2：code 为字符串枚举，前端据此分支。
"""

from __future__ import annotations

from shared.common.exception.errors import (
    AppError,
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
    InvalidFollowUpError,
    InvalidLeadStatusError,
    LeadWriteUnavailableError,
    NotFoundError,
    PermissionDeniedError,
)


def translate(exc: Exception) -> AppError:
    if isinstance(exc, PermissionDeniedError):
        return ForbiddenError(str(exc))
    if isinstance(exc, NotFoundError):
        return NotFoundHttp(str(exc))
    if isinstance(exc, InvalidFollowUpError | InvalidLeadStatusError):
        return ValidationHttp(str(exc))
    if isinstance(exc, LeadWriteUnavailableError):
        return UpstreamError(str(exc))
    return AppError(str(exc))
