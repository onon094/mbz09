"""FR-029 会话查看用例（只读）。

授权依据：docs/数据表调用说明_v0.5.md §1 读写矩阵，
「学情与后台」需要读取会话，来源为 SQL 只读投影。
"""

from __future__ import annotations

from datetime import datetime

from ..domain.error import InvalidFilterError
from ..domain.models import ConversationDetail, PageResult
from ..domain.ports import ConversationReadPort
from .authorize import PERM_CONVERSATION_READ, ensure_permission
from .config import DEFAULT_CONFIG, AdminConfig

ALLOWED_SOURCES = ("sales", "teaching")


class ListConversations:
    """会话列表：按 conversation_id 归组，支持来源/学员/时间筛选。"""

    def __init__(
        self,
        repository: ConversationReadPort,
        config: AdminConfig = DEFAULT_CONFIG,
    ) -> None:
        self._repository = repository
        self._config = config

    async def execute(
        self,
        *,
        granted: frozenset[str],
        source: str | None = None,
        user_id: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> PageResult:
        ensure_permission(granted, PERM_CONVERSATION_READ)
        # docs/shared-agent-integration-v2.md §5：
        # 「会话分来源码不能自动换成全来源权限」——必须显式指定来源。
        if source is None:
            raise InvalidFilterError("必须指定来源：sales 或 teaching")
        if source not in ALLOWED_SOURCES:
            raise InvalidFilterError("来源只能是 sales 或 teaching")

        size = page_size or self._config.default_page_size
        size = max(1, min(size, self._config.max_page_size))
        items, total = await self._repository.list_conversations(
            source=source,
            user_id=user_id,
            date_from=date_from,
            date_to=date_to,
            page=page,
            page_size=size,
        )
        return PageResult(items=tuple(items), page=page, page_size=size, total=total)


class GetConversation:
    """会话详情：全部消息按 sequence_no 升序。"""

    def __init__(self, repository: ConversationReadPort) -> None:
        self._repository = repository

    async def execute(
        self, *, granted: frozenset[str], conversation_id: str
    ) -> ConversationDetail:
        ensure_permission(granted, PERM_CONVERSATION_READ)
        messages = await self._repository.get_conversation(conversation_id)
        source = await self._repository.source_of(conversation_id)
        return ConversationDetail(
            conversation_id=conversation_id,
            source=source or "sales",
            messages=tuple(messages),
        )
