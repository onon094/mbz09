"""组长维护的显式模型注册点；所有表共享唯一 Base.metadata。"""

from shared.infrastructure.db.models.audit import OperationLog
from shared.infrastructure.db.models.conversation import ConversationMessage
from shared.infrastructure.db.models.identity import (
    SysRole,
    SysRolePermission,
    SysUser,
    SysUserRole,
)
from shared.infrastructure.db.models.llm_usage import LlmTokenUsage
from shared.infrastructure.db.models.practice import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeQuotaReset,
    PracticeSession,
)
from shared.infrastructure.db.models.sales import CrmLead, SalesFaq
from shared.infrastructure.db.models.teaching import KnowledgeDocument

__all__ = [
    "OperationLog",
    "SysUser",
    "SysRole",
    "SysUserRole",
    "SysRolePermission",
    "PracticeSession",
    "PracticeQuestion",
    "PracticeAnswer",
    "PracticeQuotaReset",
    "CrmLead",
    "SalesFaq",
    "KnowledgeDocument",
    "ConversationMessage",
    "LlmTokenUsage",
]
