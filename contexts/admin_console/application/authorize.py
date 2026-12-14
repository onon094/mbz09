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

#: 数据范围（不新增表字段，用权限码表达）：全部 / 仅本人
PERM_LEAD_READ_OWN = "admin:lead:read:own"

#: 新管理后台新增的三组权限（学情 / 系统配置 / 运行监控）
#: 统计口径：新前端的路由 meta.perm 直接读这些码，缺一个就进不去对应页面。
PERM_STUDENT_READ = "admin:student:read"
PERM_CONFIG_READ = "admin:config:read"
PERM_CONFIG_WRITE = "admin:config:write"
PERM_MONITOR_READ = "admin:monitor:read"

ALL_PERMISSIONS: tuple[str, ...] = (
    PERM_LEAD_READ,
    PERM_LEAD_READ_OWN,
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
    PERM_STUDENT_READ,
    PERM_CONFIG_READ,
    PERM_CONFIG_WRITE,
    PERM_MONITOR_READ,
)

#: 权限码 → (中文说明, 分组)。管理界面按分组聚合成树。
#: 分组名同时充当树上的「模块」节点。
PERMISSION_LABELS: dict[str, tuple[str, str]] = {
    PERM_LEAD_READ: ("查看全部线索", "线索"),
    PERM_LEAD_READ_OWN: ("查看本人负责的线索", "线索"),
    PERM_LEAD_FOLLOW: ("跟进线索并记录", "线索"),
    PERM_CONVERSATION_READ: ("查看客服/助教会话", "会话"),
    PERM_QUESTION_READ: ("查看题库", "教学"),
    PERM_DOCUMENT_READ: ("查看课件文档", "知识库"),
    PERM_DOCUMENT_INDEX: ("触发课件向量化", "知识库"),
    PERM_PRACTICE_READ: ("查看练习记录", "教学"),
    PERM_STUDENT_READ: ("查看学员学情分析", "教学"),
    PERM_USER_READ: ("查看后台用户", "权限"),
    PERM_USER_WRITE: ("管理后台用户与角色", "权限"),
    PERM_FAQ_READ: ("查看 FAQ", "运营"),
    PERM_FAQ_WRITE: ("编辑并发布 FAQ", "运营"),
    PERM_AUDIT_READ: ("查看操作审计", "运维"),
    PERM_CONFIG_READ: ("查看系统配置", "运维"),
    PERM_CONFIG_WRITE: ("修改运行参数", "运维"),
    PERM_MONITOR_READ: ("查看运行监控", "运维"),
}


def ensure_permission(granted: frozenset[str], required: str) -> None:
    """缺少权限码即拒绝（403）。"""
    if required not in granted:
        raise PermissionDeniedError(f"缺少权限：{required}")
