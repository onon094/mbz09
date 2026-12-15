"""管理后台 DTO。

遵循 docs/api-contract.md：
- 字段 snake_case（组长 2026-12-11 确认）
- 时间 ISO 8601 UTC，以 Z 结尾
- 成功直接返回业务对象；列表为 {items, page, page_size, total}
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field, field_serializer

T = TypeVar("T")


def iso_z(value: datetime | None) -> str | None:
    """统一输出形如 2026-12-11T08:00:00Z 的时间。"""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class PageOut(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int


class LeadItemOut(BaseModel):
    lead_id: str
    name: str | None = None
    phone_masked: str | None = None
    course_id: str | None = None
    category_id: str | None = None
    source: str
    status: str
    vip_registered: bool | None = None
    sales_user_id: str | None = None
    last_follow_up_at: datetime | None = None
    created_at: datetime

    @field_serializer("last_follow_up_at", "created_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


class FollowUpEntryOut(BaseModel):
    follow_up_id: str
    sales_user_id: str
    content: str
    created_at: datetime

    @field_serializer("created_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


class LeadDetailOut(BaseModel):
    lead_id: str
    name: str | None = None
    phone_masked: str | None = None
    contact: str | None = None
    course_id: str | None = None
    category_id: str | None = None
    source: str
    status: str
    vip_registered: bool | None = None
    remark: str | None = None
    sales_user_id: str | None = None
    conversation_id: str | None = None
    last_follow_up_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    follow_up_history: list[FollowUpEntryOut] = Field(default_factory=list)

    @field_serializer("last_follow_up_at", "created_at", "updated_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


class FollowUpRequest(BaseModel):
    content: str = Field(min_length=1, max_length=500, description="跟进内容")
    status: str | None = Field(default=None, description="new/contacted/converted/closed，不传则不变")


class FollowUpResultOut(BaseModel):
    lead_id: str
    status: str
    sales_user_id: str
    last_follow_up_at: datetime
    entry: FollowUpEntryOut

    @field_serializer("last_follow_up_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


# ---------------------------------------------------------------- 会话（FR-029）
class ConversationItemOut(BaseModel):
    conversation_id: str
    source: str
    user_id: str | None = None
    visitor_id: str | None = None
    message_count: int
    first_at: datetime
    last_at: datetime

    @field_serializer("first_at", "last_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


class MessageOut(BaseModel):
    message_id: str
    role: str
    message: str
    course_id: str | None = None
    source_refs: list | None = None
    sequence_no: int
    create_time: datetime

    @field_serializer("create_time")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


class ConversationDetailOut(BaseModel):
    conversation_id: str
    source: str
    messages: list[MessageOut]


# ---------------------------------------------------------------- 题目（FR-027 只读）
class QuestionItemOut(BaseModel):
    question_id: str
    practice_id: str
    video_id: str | None = None
    chapter_id: str | None = None
    question_type: str
    status: str
    full_score: float
    created_at: datetime
    # 练习上下文：题目按学员逐次生成，便于后台按课程/来源辨认。
    sort_order: int = 0
    course_id: str | None = None
    course_title: str | None = None
    student_id: str | None = None
    session_type: str | None = None
    submitted_at: datetime | None = None
    # 原始结构供后续结构化消费；question_text / reference_answer_text
    # 为后台列表直接展示用的可读文本。
    content: dict[str, Any] = Field(default_factory=dict)
    reference_answer: dict[str, Any] = Field(default_factory=dict)
    explanation: str | None = None
    question_text: str = ""
    reference_answer_text: str = ""

    @field_serializer("created_at", "submitted_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


# ---------------------------------------------------------------- 课件文档（FR-030 只读）
class DocumentItemOut(BaseModel):
    document_id: str
    course_id: str
    title: str
    file_type: str
    version: int
    status: str
    chunk_count: int
    indexed_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime

    @field_serializer("indexed_at", "created_at", "updated_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


# ---------------------------------------------------------------- 练习记录（FR-033 只读）
class PracticeSessionItemOut(BaseModel):
    practice_id: str
    student_id: str
    course_id: str
    course_title: str
    session_type: str
    status: str
    started_at: datetime
    submitted_at: datetime | None = None
    total_score: float | None = None
    full_score: float
    answered_count: int
    correct_count: int

    @field_serializer("started_at", "submitted_at")
    def _ser_time(self, value: datetime | None) -> str | None:
        return iso_z(value)


class AnswerDetailOut(BaseModel):
    question_id: str
    question_type: str
    chapter_id: str | None = None
    full_score: float
    is_correct: bool | None = None
    score: float | None = None
    grading_status: str
    feedback: str | None = None
    answered_at: datetime

    @field_serializer("answered_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


class PracticeQuotaResetRequest(BaseModel):
    """重置今日已用次数：练习或考试二选一。"""

    session_type: Literal["practice", "chapter_exam"] = Field(
        description="practice=自主练习，chapter_exam=章节考试"
    )


class PracticeQuotaResetOut(BaseModel):
    student_id: str
    session_type: Literal["practice", "chapter_exam"]
    quota_date: str
    reset_at: datetime
    used_before: int

    @field_serializer("reset_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


# ---------------------------------------------------------------- 向量化触发（FR-031）
class IndexingAcceptedOut(BaseModel):
    scope: Literal["document", "all"]
    document_id: str | None = None
    status: Literal["triggered"]


# ---------------------------------------------------------------- 上传与知识库（FR-030/031）
class UploadResultOut(BaseModel):
    course_id: str
    title: str
    file_path: str
    file_type: str
    size_bytes: int
    rebuild: KbRebuildOut


class KbRebuildOut(BaseModel):
    processed: int
    skipped: int
    failed: int
    total_chunks: int
    errors: list[dict] = Field(default_factory=list)


class KbRebuildRequest(BaseModel):
    course_id: str | None = Field(default=None, description="不传=全部课程")
    force: bool = Field(default=False, description="true 会重算全库，费用高，前端需二次确认")


class KbDocumentOut(BaseModel):
    """助教返回的单个文档状态，字段原样透传。"""

    document_id: str | None = None
    course_id: str | None = None
    title: str | None = None
    version: int | None = None
    status: str | None = None
    chunk_count: int | None = None
    indexed_at: str | None = None
    error_message: str | None = None


class KbStatusOut(BaseModel):
    #: 知识库状态来自助教服务；能拿到响应即说明数据源可用，前端据此决定是否展示指标卡。
    source_available: bool = True
    is_rebuilding: bool
    total_documents: int
    ready_documents: int
    indexing_documents: int
    failed_documents: int
    pending_documents: int
    total_chunks: int
    documents: list[dict] = Field(default_factory=list)


# ---------------------------------------------------------------- 用户与角色（ManageUsers）
class UserItemOut(BaseModel):
    user_id: str
    username: str
    display_name: str | None = None
    phone_masked: str | None = None
    status: Literal["active", "disabled"]
    created_at: datetime
    role_codes: list[str] = Field(default_factory=list)

    @field_serializer("created_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


class UpdateUserStatusRequest(BaseModel):
    status: Literal["active", "disabled"]


class AssignRolesRequest(BaseModel):
    role_codes: list[str] = Field(default_factory=list, description="整份替换，传空数组=清空角色")


class RoleOut(BaseModel):
    role_id: str
    role_code: str
    role_name: str
    permissions: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------- 用户增删 + 权限码（三期）
class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, max_length=100)
    #: 新后台「新建账号」表单会一并提交手机号与状态；缺字段会被静默丢弃，这里必须声明。
    phone: str | None = Field(default=None, max_length=20)
    status: Literal["active", "disabled"] = "active"
    role_codes: list[str] = Field(default_factory=list)


class ReplacePermissionsRequest(BaseModel):
    permission_codes: list[str] = Field(
        default_factory=list, description="整份替换，传空数组=清空该角色权限"
    )


# ---------------------------------------------------------------- FAQ（FR-032）
class FaqItemOut(BaseModel):
    faq_id: str
    category: str
    question: str
    answer: str
    keywords: str = ""
    status: Literal["active", "disabled"]
    published_rev: int = 0
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


class FaqCreateRequest(BaseModel):
    category: str = Field(default="enrollment", max_length=50)
    question: str = Field(min_length=2, max_length=500)
    answer: str = Field(min_length=1, max_length=8000)
    keywords: str = Field(default="", max_length=500)


class FaqUpdateRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=8000)
    keywords: str = Field(default="", max_length=500)
    category: str | None = Field(default=None, max_length=50)


class FaqCategoryOut(BaseModel):
    code: str
    name: str


class FaqRebuildOut(BaseModel):
    published: int
    disabled: int
    total_chars: int
    target_path: str


class FaqKbStatusOut(BaseModel):
    is_rebuilding: bool
    total_faqs: int
    pending_faqs: int
    published_rev: int
    published_at: str | None = None
    target_path: str
    total_chars: int


# ---------------------------------------------------------------- 审计（ViewAuditLog）
class AuditLogOut(BaseModel):
    audit_id: str
    operator_id: str
    action: str
    target_type: str
    target_id: str
    before: dict | None = None
    after: dict | None = None
    created_at: datetime
    #: 操作人昵称（联表 sys_user；账号已删时回落到 operator_id）
    operator_name: str | None = None

    @field_serializer("created_at")
    def _ser_time(self, value: datetime) -> str:
        return iso_z(value) or ""


# ---------------------------------------------------------------- 新管理后台补全（三期）
class UpdateUserRequest(BaseModel):
    """改资料：所有字段可选，只改传了的那些。"""

    username: str | None = Field(default=None, min_length=3, max_length=100)
    display_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=32)


class ResetPasswordRequest(BaseModel):
    password: str = Field(min_length=8, max_length=128)


class RoleUpsertRequest(BaseModel):
    role_code: str = Field(min_length=2, max_length=50)
    role_name: str = Field(min_length=1, max_length=100)


class RoleMatrixItemOut(BaseModel):
    role_id: str
    role_code: str
    role_name: str
    permissions: list[str] = Field(default_factory=list)
    user_count: int = 0


class PermissionItemOut(BaseModel):
    code: str
    label: str
    group: str


class PermissionNodeOut(BaseModel):
    """权限树节点：module 是分组，resource 是权限码本身。"""

    key: str
    label: str
    level: Literal["module", "resource"]
    code: str | None = None
    children: list[PermissionNodeOut] = Field(default_factory=list)


class PermissionCreateRequest(BaseModel):
    code: str = Field(min_length=6, max_length=100)
    label: str = Field(default="", max_length=100)
    group: str = Field(default="自定义", max_length=50)


class PermissionUpdateRequest(BaseModel):
    label: str | None = Field(default=None, max_length=100)
    group: str | None = Field(default=None, max_length=50)


class ConfigEditableOut(BaseModel):
    key: str
    label: str
    unit: str
    description: str
    value: int | None = None
    editable: bool = True


class ConfigReadonlyOut(BaseModel):
    """只读配置项。

    `key` 是页面「环境变量」列要显示的变量名，前端会调 `key.toUpperCase()`，
    缺字段会直接抛 `Cannot read properties of undefined`，整页白屏（已踩过）。
    """

    key: str = ""
    label: str
    value: str
    secret: bool = False
    #: 页面「说明」列直接读取该字段，缺失时会显示空白。
    description: str = ""


class RuntimeConfigOut(BaseModel):
    editable: list[ConfigEditableOut] = Field(default_factory=list)
    readonly: list[ConfigReadonlyOut] = Field(default_factory=list)
    override_file: str = ""


class ConfigUpdateRequest(BaseModel):
    values: dict[str, int] = Field(default_factory=dict)


class HealthCheckItemOut(BaseModel):
    name: str
    ok: bool
    detail: str = ""
    latency_ms: int | None = None


class HealthCheckOut(BaseModel):
    all_ok: bool
    checks: list[HealthCheckItemOut] = Field(default_factory=list)
    checked_at: str


class KbTasksOut(BaseModel):
    source_available: bool = False
    is_rebuilding: bool = False
    total_documents: int = 0
    ready_documents: int = 0
    indexing_documents: int = 0
    failed_documents: int = 0
    tasks: list[dict] = Field(default_factory=list)


class TokenUsageItemOut(BaseModel):
    date: str
    tokens: int
    calls: int


class TokenUsageOut(BaseModel):
    available: bool = False
    reason: str | None = None
    data: list[TokenUsageItemOut] = Field(default_factory=list)


class FaqPageOut(PageOut[FaqItemOut]):
    """FAQ 列表额外带「FAQ 数据源是否可用」，前端据此提示而不是报错。"""

    source_available: bool = True
