"""管理后台应用层。

一期（FR-025~029）：线索、会话、题目（只读）、用户与角色管理
二期（FR-030~032）：课件上传 / 知识库状态 / 重建触发（走助教 HTTP 接口）、文档只读、
                    FAQ 管理（sales_faq CRUD + 发布）
三期：练习记录与作答明细（只读）、操作审计查询、用户增删、权限码整份替换

仍未实现（等外部条件，不当作现成功能）：
- 课程管理（外部课程 API 无文档）、题目上下架（practice 端口）、文档删除（teaching 无端口）
- 配置中心（需写公共配置）、系统监控（无 token 用量与任务表）
"""

from .audit import ListAuditLogs
from .conversations import GetConversation, ListConversations
from .documents import ListDocuments
from .faq import (
    CreateFaq,
    DeleteFaq,
    GetFaq,
    GetFaqKbStatus,
    ListFaqCategories,
    ListFaqs,
    RebuildFaq,
    UpdateFaq,
)
from .kb import GetKbStatus, RebuildKnowledgeBase
from .leads import AddFollowUp, GetLead, ListLeads
from .practice_quota import ResetPracticeQuota
from .practice_records import GetPracticeAnswers, ListPracticeSessions
from .questions import ListQuestions
from .rbac import (
    CreatePermission,
    CreateRole,
    DeletePermission,
    DeleteRole,
    ListPermissions,
    ListRoleMatrix,
    PermissionTree,
    UpdatePermission,
    UpdateRole,
)
from .runtime import GetRuntimeConfig, HealthCheck, KbTasks, TokenUsage, UpdateRuntimeConfig
from .trigger_indexing import TriggerIndexing
from .upload_document import UploadDocument
from .users import (
    AssignUserRoles,
    CreateUser,
    DeleteUser,
    ListRoles,
    ListUsers,
    ReplaceRolePermissions,
    ResetUserPassword,
    UpdateUser,
    UpdateUserStatus,
)

__all__ = [
    "ListLeads",
    "GetLead",
    "AddFollowUp",
    "ListConversations",
    "GetConversation",
    "ListQuestions",
    "ListDocuments",
    "ListPracticeSessions",
    "GetPracticeAnswers",
    "ResetPracticeQuota",
    "TriggerIndexing",
    "UploadDocument",
    "GetKbStatus",
    "RebuildKnowledgeBase",
    "ListUsers",
    "UpdateUserStatus",
    "AssignUserRoles",
    "ListRoles",
    "CreateUser",
    "DeleteUser",
    "ReplaceRolePermissions",
    "ListFaqs",
    "GetFaq",
    "ListFaqCategories",
    "CreateFaq",
    "UpdateFaq",
    "DeleteFaq",
    "RebuildFaq",
    "GetFaqKbStatus",
    "ListAuditLogs",
    "UpdateUser",
    "ResetUserPassword",
    "ListRoleMatrix",
    "CreateRole",
    "UpdateRole",
    "DeleteRole",
    "ListPermissions",
    "PermissionTree",
    "CreatePermission",
    "UpdatePermission",
    "DeletePermission",
    "GetRuntimeConfig",
    "UpdateRuntimeConfig",
    "HealthCheck",
    "KbTasks",
    "TokenUsage",
]
