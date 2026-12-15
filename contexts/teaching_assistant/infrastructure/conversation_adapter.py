"""基于 shared ConversationStore 与 CachePort 的会话和反馈适配器。"""

import inspect
from typing import Any

from contexts.teaching_assistant.domain.models import AnswerType
from shared.common.util.data import utc_now
from shared.infrastructure.cache.base import CachePort
from shared.infrastructure.conversation import ConversationIdentity, ConversationStore


class SharedConversationAdapter:
    """复用 shared ConversationStore（source='teaching'）读写助教会话。"""

    def __init__(self, store: ConversationStore) -> None:
        self._store = store
        params = inspect.signature(store.append_message).parameters
        self._supports_answer_type = "answer_type" in params

    async def append_exchange(
        self,
        *,
        user_id: str,
        course_id: str,
        conversation_id: str | None,
        user_message: str,
        assistant_message: str,
        answer_type: AnswerType,
        source_refs: list[dict[str, Any]],
    ) -> tuple[str, str]:
        identity = ConversationIdentity(user_id=user_id)
        user_item = await self._store.append_message(
            identity=identity,
            source="teaching",
            role="user",
            message=user_message,
            conversation_id=conversation_id,
            course_id=course_id,
        )
        kwargs: dict[str, Any] = {
            "identity": identity,
            "source": "teaching",
            "role": "assistant",
            "message": assistant_message,
            "conversation_id": user_item.conversation_id,
            "course_id": course_id,
            "source_refs": source_refs,
        }
        if self._supports_answer_type:
            kwargs["answer_type"] = answer_type
        assistant_item = await self._store.append_message(**kwargs)
        return user_item.conversation_id, assistant_item.message_id

    async def list_recent_turns(
        self,
        *,
        user_id: str,
        conversation_id: str,
        limit: int = 6,
    ) -> list[dict[str, str]]:
        identity = ConversationIdentity(user_id=user_id)
        rows = await self._store.list_messages(
            identity=identity,
            source="teaching",
            conversation_id=conversation_id,
            limit=100,
            after_sequence=0,
        )
        recent = rows[-limit:] if limit > 0 else rows
        return [{"role": item.role, "message": item.message} for item in recent]

    async def list_conversations(
        self,
        *,
        user_id: str,
        page: int,
        page_size: int,
    ) -> list[dict[str, Any]]:
        identity = ConversationIdentity(user_id=user_id)
        rows = await self._store.list_conversations(
            identity=identity,
            source="teaching",
            page=page,
            page_size=page_size,
        )
        result: list[dict[str, Any]] = []
        for row in rows:
            last_time = row.get("last_message_time")
            result.append(
                {
                    "conversation_id": row["conversation_id"],
                    "last_message_time": last_time.isoformat()
                    if hasattr(last_time, "isoformat")
                    else last_time,
                    "message_count": int(row.get("message_count", 0)),
                }
            )
        return result

    async def list_messages(
        self,
        *,
        user_id: str,
        conversation_id: str,
        limit: int,
        after_sequence: int,
    ) -> list[dict[str, Any]]:
        identity = ConversationIdentity(user_id=user_id)
        rows = await self._store.list_messages(
            identity=identity,
            source="teaching",
            conversation_id=conversation_id,
            limit=limit,
            after_sequence=after_sequence,
        )
        items: list[dict[str, Any]] = []
        for row in rows:
            refs = row.source_refs or []
            inferred_type = getattr(row, "answer_type", None)
            if row.role == "assistant" and not inferred_type:
                inferred_type = "grounded" if refs else "not_found"
            items.append(
                {
                    "message_id": row.message_id,
                    "conversation_id": row.conversation_id,
                    "role": row.role,
                    "message": row.message,
                    "course_id": row.course_id,
                    "answer_type": inferred_type,
                    "source_refs": refs,
                    "sequence_no": row.sequence_no,
                    "create_time": row.create_time.isoformat(),
                }
            )
        return items

    async def delete_conversation(
        self,
        *,
        user_id: str,
        conversation_id: str,
    ) -> None:
        identity = ConversationIdentity(user_id=user_id)
        await self._store.delete_conversation(
            identity=identity,
            source="teaching",
            conversation_id=conversation_id,
        )


class CacheFeedbackAdapter:
    """将点赞/点踩反馈写入模块隔离缓存命名空间（不新增未冻结 SQL 表）。"""

    def __init__(self, cache: CachePort, *, ttl_seconds: int = 30 * 24 * 3600) -> None:
        self._cache = cache
        self._ttl_seconds = ttl_seconds

    async def save_feedback(
        self,
        *,
        user_id: str,
        conversation_id: str,
        message_id: str,
        rating: str,
        reason: str | None = None,
    ) -> None:
        key = f"teaching:feedback:{user_id}:{message_id}"
        payload = {
            "user_id": user_id,
            "conversation_id": conversation_id,
            "message_id": message_id,
            "rating": rating,
            "reason": reason,
            "created_at": utc_now().isoformat(),
        }
        await self._cache.set(key, payload, ttl=self._ttl_seconds)
