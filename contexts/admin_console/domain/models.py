"""管理后台领域模型。

严格遵循：
- docs/数据表调用说明_v0.5.md §4：follow_up_history 的 JSON 结构为
  [{"follow_up_id","sales_user_id","content","created_at"}]
- docs/database-contract.md：crm_lead 由 sales 写入，后台按权限访问
- 字段命名 snake_case（组长 2026-12-11 确认）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

#: 线索状态，与 crm_lead 的 CheckConstraint 一致
LeadStatus = ("new", "contacted", "converted", "closed")


@dataclass(frozen=True)
class FollowUpEntry:
    """一条跟进记录，字段名与 v0.5 冻结结构一致。"""

    follow_up_id: str
    sales_user_id: str
    content: str
    created_at: datetime

    def to_dict(self) -> dict:
        return {
            "follow_up_id": self.follow_up_id,
            "sales_user_id": self.sales_user_id,
            "content": self.content,
            "created_at": self.created_at.isoformat().replace("+00:00", "Z"),
        }


@dataclass(frozen=True)
class LeadRecord:
    """线索原始记录（跟进历史尚未解析），跨端口传递的纯数据。"""

    lead_id: str
    name: str | None
    phone: str | None
    contact: str | None
    course_id: str | None
    category_id: str | None
    source: str
    status: str
    vip_registered: bool | None
    remark: str | None
    sales_user_id: str | None
    conversation_id: str | None
    last_follow_up_at: datetime | None
    created_at: datetime
    updated_at: datetime
    follow_up_history: list[dict]


@dataclass(frozen=True)
class LeadSummary:
    """线索列表项（电话已脱敏）。"""

    lead_id: str
    name: str | None
    phone_masked: str | None
    course_id: str | None
    category_id: str | None
    source: str
    status: str
    vip_registered: bool | None
    sales_user_id: str | None
    last_follow_up_at: datetime | None
    created_at: datetime


@dataclass(frozen=True)
class LeadDetail:
    """线索详情，含完整跟进历史（倒序）。"""

    lead_id: str
    name: str | None
    phone_masked: str | None
    contact: str | None
    course_id: str | None
    category_id: str | None
    source: str
    status: str
    vip_registered: bool | None
    remark: str | None
    sales_user_id: str | None
    conversation_id: str | None
    last_follow_up_at: datetime | None
    created_at: datetime
    updated_at: datetime
    follow_up_history: tuple[FollowUpEntry, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class FollowUpResult:
    """一次跟进的结果。"""

    lead_id: str
    status: str
    sales_user_id: str
    last_follow_up_at: datetime
    entry: FollowUpEntry


@dataclass(frozen=True)
class ConversationSummary:
    """会话列表项（按 conversation_id 归组）。"""

    conversation_id: str
    source: str
    user_id: str | None
    visitor_id: str | None
    message_count: int
    first_at: datetime
    last_at: datetime


@dataclass(frozen=True)
class ConversationMessageView:
    """单条会话消息。"""

    message_id: str
    role: str
    message: str
    course_id: str | None
    source_refs: list | None
    sequence_no: int
    create_time: datetime


@dataclass(frozen=True)
class ConversationDetail:
    conversation_id: str
    source: str
    messages: tuple[ConversationMessageView, ...]


@dataclass(frozen=True)
class QuestionSummary:
    """题目只读投影：含题干、参考答案与所属练习上下文。

    练习按学员逐次生成，题目本身不含学员姓名；管理端通过 practice_id
    关联 practice_session，展示课程、练习类型和提交时间。
    """

    question_id: str
    practice_id: str
    video_id: str | None
    chapter_id: str | None
    question_type: str
    status: str
    full_score: float
    created_at: datetime
    # 以下为 2026-12-15 后台题目详情展示新增。给默认值是为了兼容
    # 旧调用方与测试夹具；实际 SQL 查询会填充全部字段。
    sort_order: int = 0
    course_id: str | None = None
    course_title: str | None = None
    student_id: str | None = None
    session_type: str | None = None
    submitted_at: datetime | None = None
    content: dict[str, Any] = field(default_factory=dict)
    reference_answer: dict[str, Any] = field(default_factory=dict)
    explanation: str | None = None


@dataclass(frozen=True)
class DocumentSummary:
    """课件文档列表项（FR-030 只读部分）。"""

    document_id: str
    course_id: str
    title: str
    file_type: str
    version: int
    status: str
    chunk_count: int
    indexed_at: datetime | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class PracticeSessionSummary:
    """练习/考试会话摘要（FR-033 只读部分）。"""

    practice_id: str
    student_id: str
    course_id: str
    course_title: str
    session_type: str
    status: str
    started_at: datetime
    submitted_at: datetime | None
    total_score: float | None
    full_score: float
    answered_count: int
    correct_count: int


@dataclass(frozen=True)
class PracticeQuotaResetItem:
    """单个限额类型在重置前的已用次数。"""

    session_type: str
    used_before: int


@dataclass(frozen=True)
class PracticeQuotaResetResult:
    """一次「重置学员今日次数」的结果。

    重置不删除历史数据：`used_before` 是重置前计入限额的会话数，
    重置后这些会话不再计入当日额度。
    """

    student_id: str
    quota_date: str
    reset_at: datetime
    items: tuple[PracticeQuotaResetItem, ...]


@dataclass(frozen=True)
class AnswerDetail:
    """单题作答明细（FR-033 只读部分）。"""

    question_id: str
    question_type: str
    chapter_id: str | None
    full_score: float
    is_correct: bool | None
    score: float | None
    grading_status: str
    feedback: str | None
    answered_at: datetime


@dataclass(frozen=True)
class KbStatus:
    """助教知识库状态（teaching /kb/status 的投影）。"""

    is_rebuilding: bool
    total_documents: int
    ready_documents: int
    indexing_documents: int
    failed_documents: int
    pending_documents: int
    total_chunks: int
    documents: tuple[dict, ...] = ()


@dataclass(frozen=True)
class KbRebuildResult:
    """一次重建的结果（teaching /kb/rebuild 的投影）。"""

    processed: int
    skipped: int
    failed: int
    total_chunks: int
    errors: tuple[dict, ...] = ()


@dataclass(frozen=True)
class UploadedDocument:
    """上传成功后返回给前端的信息。"""

    course_id: str
    title: str
    file_path: str
    file_type: str
    size_bytes: int


@dataclass(frozen=True)
class AdminUserSummary:
    """后台用户列表项（不返回任何凭证字段）。"""

    user_id: str
    username: str
    display_name: str | None
    phone_masked: str | None
    status: str
    created_at: datetime
    role_codes: tuple[str, ...] = ()


@dataclass(frozen=True)
class RoleSummary:
    """角色及其权限码。"""

    role_id: str
    role_code: str
    role_name: str
    permissions: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageResult:
    """分页结果，对应 api-contract §2 的 {items,page,page_size,total}。"""

    items: tuple[object, ...]
    page: int
    page_size: int
    total: int


@dataclass(frozen=True)
class FaqItem:
    """销售助手 FAQ 词条（FR-032）。"""

    faq_id: str
    category: str
    question: str
    answer: str
    keywords: str
    status: str
    published_rev: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class FaqRebuildResult:
    """FAQ 发布（DB → 检索文件）的结果。"""

    published: int
    disabled: int
    total_chars: int
    target_path: str


@dataclass(frozen=True)
class AuditLogItem:
    """操作审计投影（operation_log 只读）。"""

    audit_id: str
    operator_id: str
    action: str
    target_type: str
    target_id: str
    before: dict | None
    after: dict | None
    created_at: datetime
    #: 操作人昵称（联表 sys_user 取 display_name；账号已删时回落到 operator_id）
    operator_name: str | None = None
