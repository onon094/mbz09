"""权限码与判定。

需求 §12.2 / admin_console README：权限校验在应用层完成，不依赖前端隐藏按钮。
"""

from __future__ import annotations

from ..domain.error import PermissionDeniedError

#: 第一期权限码
PERM_LEAD_READ = "admin:lead:read"
PERM_LEAD_FOLLOW = "admin:lead:follow"
PERM_CONVERSATION_READ = "admin:conversation:read"
PERM_QUESTION_READ = "admin:question:read"

#: 二期/三期只读权限码（docs/shared-agent-integration-v2.md §5 建议候选，
#: 需组长批准授权矩阵后再 seed）
PERM_DOCUMENT_READ = "admin:document:read"
PERM_DOCUMENT_INDEX = "admin:document:index"
PERM_PRACTICE_READ = "admin:practice:read"

#: 用户与角色管理（ManageUsers）
PERM_USER_READ = "admin:user:read"
PERM_USER_WRITE = "admin:user:write"

#: 三期：FAQ 管理（FR-032）与操作审计查询
PERM_FAQ_READ = "admin:faq:read"
PERM_FAQ_WRITE = "admin:faq:write"
PERM_AUDIT_READ = "admin:audit:read"

ALL_PERMISSIONS: tuple[str, ...] = (
    PERM_LEAD_READ,
    PERM_LEAD_FOLLOW,
    PERM_CONVERSATION_READ,
    PERM_QUESTION_READ,
    PERM_DOCUMENT_READ,
    PERM_DOCUMENT_INDEX,
    PERM_PRACTICE_READ,
    PERM_USER_READ,
    PERM_USER_WRITE,
    PERM_FAQ_READ,
    PERM_FAQ_WRITE,
    PERM_AUDIT_READ,
)


def ensure_permission(granted: frozenset[str], required: str) -> None:
    """缺少权限码即拒绝（403）。"""
    if required not in granted:
        raise PermissionDeniedError(f"缺少权限：{required}")
