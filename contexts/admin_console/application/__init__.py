"""管理后台应用层。

第一期（FR-025~029）：线索、会话、题目（只读）、用户与角色管理
二期（FR-030~032）：课件上传 / 知识库状态 / 重建触发（走助教 HTTP 接口）、文档只读
三期读部分（FR-033）：练习记录与作答明细

未实现（依据 docs/shared-agent-integration-v2.md §4「待办不能当现成功能用」）：
- 平台登录换本地凭证、审计落表、课程管理（外部 API）、题目上下架（practice 端口）
- 文档删除（助教无删除端口）、FAQ 向量库（sales_faq 未实现）
- 配置中心（需写公共配置）、系统监控（无 token 用量与任务表）
"""

from .conversations import GetConversation, ListConversations
from .documents import ListDocuments
from .kb import GetKbStatus, RebuildKnowledgeBase
from .leads import AddFollowUp, GetLead, ListLeads
from .practice_records import GetPracticeAnswers, ListPracticeSessions
from .questions import ListQuestions
from .trigger_indexing import TriggerIndexing
from .upload_document import UploadDocument
from .users import AssignUserRoles, ListRoles, ListUsers, UpdateUserStatus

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
    "TriggerIndexing",
    "UploadDocument",
    "GetKbStatus",
    "RebuildKnowledgeBase",
    "ListUsers",
    "UpdateUserStatus",
    "AssignUserRoles",
    "ListRoles",
]
