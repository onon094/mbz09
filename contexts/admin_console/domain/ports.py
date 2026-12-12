"""出站端口。

边界（docs/数据表调用说明_v0.5.md §1、§7）：
- crm_lead 的写入方是「营销客服」；后台「通过各自领域提供的管理能力」访问
- 因此写跟进走 LeadWritePort，不直接写其他领域的 ORM
- 读线索由后台按权限进行（database-contract：crm_lead「后台按权限访问」）
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from .models import (
    AdminUserSummary,
    AnswerDetail,
    ConversationMessageView,
    ConversationSummary,
    DocumentSummary,
    FollowUpEntry,
    LeadRecord,
    LeadSummary,
    PracticeSessionSummary,
    QuestionSummary,
    RoleSummary,
)


class LeadReadRepository(Protocol):
    """线索只读查询。"""

    async def list_leads(
        self,
        *,
        status: str | None,
        keyword: str | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[LeadSummary], int]: ...

    async def get_lead(self, lead_id: str) -> LeadRecord | None:
        """返回线索原始记录（含未解析的 follow_up_history）。"""
        ...


class LeadWritePort(Protocol):
    """线索跟进写入能力（应由 sales 领域提供）。

    约定：实现方在**单个事务内**更新
    follow_up_history、sales_user_id、last_follow_up_at、status、updated_at。
    """

    async def append_follow_up(
        self,
        lead_id: str,
        *,
        entry: FollowUpEntry,
        status: str,
        operator_id: str,
        at: datetime,
    ) -> None: ...


class UnitOfWork(Protocol):
    """事务边界，由用例控制（docs/port-contract.md §2）。"""

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class PermissionRepository(Protocol):
    """RBAC：用户 → 角色 → 权限码。"""

    async def permissions_of(self, user_id: str) -> frozenset[str]: ...


class QuestionReadPort(Protocol):
    """题目只读查询（FR-027 读部分）。

    依据 docs/shared-agent-integration-v2.md §6：analytics/admin 可做「本人只读投影」。
    状态变更（上下架）需 practice 端口，本期不做。
    """

    async def list_questions(
        self,
        *,
        question_type: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[QuestionSummary], int]: ...


class DocumentReadPort(Protocol):
    """课件文档只读查询（FR-030 读部分）。

    knowledge_document 的写入属 teaching；后台只读，不做上传/删除/向量化。
    """

    async def list_documents(
        self,
        *,
        course_id: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[DocumentSummary], int]: ...

    async def get_document(self, document_id: str) -> DocumentSummary | None: ...


class IndexingPort(Protocol):
    """向量化触发能力（FR-031），应由 teaching 领域提供。

    执行方负责：切块 → embedding → 写入 Milvus →
    回写 knowledge_document 的 status / indexed_at / chunk_count / error_message。

    后台不实现该管线，只调用。
    """

    async def trigger_indexing(self, document_id: str | None = None) -> None:
        """触发指定文档（或全量，document_id=None）重新切块并向量化。"""
        ...


class TeachingKbPort(Protocol):
    """助教知识库 HTTP 能力（FR-030/031）。

    依据《组员4后台及学情对接文档》§1 方式 A：
    管理端可用 HTTPClient 带管理员 JWT 直接调用 /api/v1/teaching/kb/*。
    """

    async def status(self, course_id: str | None = None) -> dict:
        """GET /teaching/kb/status → 原始 JSON。"""
        ...

    async def rebuild(
        self,
        *,
        course_id: str | None = None,
        targets: list[dict] | None = None,
        force: bool = False,
    ) -> dict:
        """POST /teaching/kb/rebuild → 原始 JSON。"""
        ...


class DocumentStoragePort(Protocol):
    """课件文件落盘（必须落在助教的受控目录 TA_DOCS_ROOT 下）。"""

    async def save(
        self, *, course_id: str, filename: str, content: bytes
    ) -> tuple[str, int]:
        """保存文件，返回 (相对路径, 字节数)。"""
        ...


class PracticeReadPort(Protocol):
    """练习记录与作答明细只读查询（FR-033 读部分）。"""

    async def list_sessions(
        self,
        *,
        student_id: str | None,
        course_id: str | None,
        session_type: str | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[PracticeSessionSummary], int]: ...

    async def get_session_answers(
        self, practice_id: str
    ) -> Sequence[AnswerDetail]: ...


class ConversationReadPort(Protocol):
    """会话只读查询（FR-029）。

    依据 docs/数据表调用说明_v0.5.md §1：后台可通过 SQL 只读投影读取会话。
    """

    async def list_conversations(
        self,
        *,
        source: str | None,
        user_id: str | None,
        date_from,
        date_to,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[ConversationSummary], int]: ...

    async def get_conversation(
        self, conversation_id: str
    ) -> Sequence[ConversationMessageView]: ...

    async def source_of(self, conversation_id: str) -> str | None: ...

class UserAdminPort(Protocol):
    """用户与角色管理（ManageUsers）。

    依据 docs/数据表调用说明_v0.5.md §1：
    sys_user / sys_role / sys_user_role / sys_role_permission 的写入归组员4。
    """

    async def list_users(
        self,
        *,
        keyword: str | None,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[Sequence[AdminUserSummary], int]: ...

    async def get_user(self, user_id: str) -> AdminUserSummary | None: ...

    async def update_status(self, user_id: str, status: str) -> None: ...

    async def replace_roles(self, user_id: str, role_codes: Sequence[str]) -> None: ...

    async def list_roles(self) -> Sequence[RoleSummary]: ...

    async def known_role_codes(self) -> frozenset[str]: ...