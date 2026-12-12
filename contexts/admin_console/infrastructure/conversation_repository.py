"""conversation_message 只读仓储（FR-029）。

授权依据：docs/数据表调用说明_v0.5.md §1 读写矩阵
    「学情与后台」需要读取：……线索、会话；数据来源：SQL 只读投影
因此后台可直接只读该表，无需额外批准。

约束：
- 只读，绝不写入
- 不另建会话表
- 按 conversation_id 归组，消息按 sequence_no 升序
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import ConversationMessage

from ..domain.models import (
    ConversationMessageView,
    ConversationSummary,
)


class SqlConversationReadRepository:
    """后台会话查询（只读）。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_conversations(
        self,
        *,
        source: str | None,
        user_id: str | None,
        date_from: datetime | None,
        date_to: datetime | None,
        page: int,
        page_size: int,
    ) -> tuple[list[ConversationSummary], int]:
        conditions = []
        if source:
            conditions.append(ConversationMessage.source == source)
        if user_id:
            conditions.append(ConversationMessage.user_id == user_id)
        if date_from is not None:
            conditions.append(ConversationMessage.create_time >= date_from)
        if date_to is not None:
            conditions.append(ConversationMessage.create_time <= date_to)

        grouped = (
            select(
                ConversationMessage.conversation_id.label("conversation_id"),
                func.max(ConversationMessage.source).label("source"),
                func.max(ConversationMessage.user_id).label("user_id"),
                func.max(ConversationMessage.visitor_id).label("visitor_id"),
                func.count(ConversationMessage.message_id).label("message_count"),
                func.min(ConversationMessage.create_time).label("first_at"),
                func.max(ConversationMessage.create_time).label("last_at"),
            )
            .where(*conditions)
            .group_by(ConversationMessage.conversation_id)
            .subquery()
        )

        total = (
            await self._session.execute(select(func.count()).select_from(grouped))
        ).scalar_one()

        stmt = (
            select(grouped)
            .order_by(grouped.c.last_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).all()
        items = [
            ConversationSummary(
                conversation_id=row.conversation_id,
                source=row.source,
                user_id=row.user_id,
                visitor_id=row.visitor_id,
                message_count=int(row.message_count or 0),
                first_at=row.first_at,
                last_at=row.last_at,
            )
            for row in rows
        ]
        return items, int(total or 0)

    async def get_conversation(
        self, conversation_id: str
    ) -> list[ConversationMessageView]:
        stmt = (
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.sequence_no)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [
            ConversationMessageView(
                message_id=row.message_id,
                role=row.role,
                message=row.message,
                course_id=row.course_id,
                source_refs=row.source_refs,
                sequence_no=row.sequence_no,
                create_time=row.create_time,
            )
            for row in rows
        ]

    async def source_of(self, conversation_id: str) -> str | None:
        stmt = select(ConversationMessage.source).where(
            ConversationMessage.conversation_id == conversation_id
        )
        return (await self._session.execute(stmt)).scalars().first()
