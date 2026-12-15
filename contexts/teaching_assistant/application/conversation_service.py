"""助教历史会话查询与回答反馈服务。"""

from typing import Any

from contexts.teaching_assistant.domain.ports import ConversationHistoryPort, FeedbackPort
from shared.common.exception.errors import ValidationError


class ConversationService:
    """查询学员个人助教历史会话及提交回答反馈。"""

    def __init__(
        self,
        *,
        history: ConversationHistoryPort,
        feedback: FeedbackPort,
    ) -> None:
        self._history = history
        self._feedback = feedback

    async def list_conversations(
        self,
        *,
        user_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict[str, Any]]:
        if page < 1 or not (1 <= page_size <= 100):
            raise ValidationError("分页参数无效")
        return await self._history.list_conversations(
            user_id=user_id,
            page=page,
            page_size=page_size,
        )

    async def list_messages(
        self,
        *,
        user_id: str,
        conversation_id: str,
        limit: int = 50,
        after_sequence: int = 0,
    ) -> list[dict[str, Any]]:
        if not (1 <= limit <= 100) or after_sequence < 0:
            raise ValidationError("消息分页参数无效")
        return await self._history.list_messages(
            user_id=user_id,
            conversation_id=conversation_id,
            limit=limit,
            after_sequence=after_sequence,
        )

    async def delete_conversation(
        self,
        *,
        user_id: str,
        conversation_id: str,
    ) -> None:
        await self._history.delete_conversation(
            user_id=user_id,
            conversation_id=conversation_id,
        )

    async def submit_feedback(
        self,
        *,
        user_id: str,
        conversation_id: str,
        message_id: str,
        rating: str,
        reason: str | None = None,
    ) -> None:
        if rating not in {"up", "down"}:
            raise ValidationError("rating 必须为 up 或 down")
        await self._feedback.save_feedback(
            user_id=user_id,
            conversation_id=conversation_id,
            message_id=message_id,
            rating=rating,
            reason=reason,
        )
