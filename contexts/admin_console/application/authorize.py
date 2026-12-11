"""权限码与判定。

需求 §12.2 / admin_console README：权限校验在应用层完成，不依赖前端隐藏按钮。
"""

from __future__ import annotations

from ..domain.error import PermissionDeniedError

#: 第一期用到的权限码；新增需同步 sys_role_permission 的种子数据
PERM_LEAD_READ = "admin:lead:read"
PERM_LEAD_FOLLOW = "admin:lead:follow"
PERM_CONVERSATION_READ = "admin:conversation:read"
PERM_QUESTION_READ = "admin:question:read"

ALL_PERMISSIONS: tuple[str, ...] = (
    PERM_LEAD_READ,
    PERM_LEAD_FOLLOW,
    PERM_CONVERSATION_READ,
    PERM_QUESTION_READ,
)


def ensure_permission(granted: "frozenset[str]", required: str) -> None:
    """缺少权限码即拒绝（403）。"""
    if required not in granted:
        raise PermissionDeniedError(f"缺少权限：{required}")
