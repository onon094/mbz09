"""会话仓储：把每轮问答写进 conversation_message（source=sales），复用公共 ConversationStore。"""

from shared.common.exception.errors import NotFoundError
from shared.infrastructure.conversation import ConversationIdentity, ConversationStore


class ConversationRepository:
    """包装公共 ConversationStore，固定 source=sales。身份在构造时注入。"""

    def __init__(self, conversation_store: ConversationStore, identity: ConversationIdentity) -> None:
        self._store = conversation_store
        self._identity = identity

    async def append_message(self, *, role: str, message: str, conversation_id: str) -> None:
        """追加一条会话消息（user 或 assistant）。"""
        await self._store.append_message(
            identity=self._identity,
            source="sales",
            role=role,
            message=message,
            conversation_id=conversation_id,
        )

    async def list_user_messages(self, conversation_id: str) -> list[str]:
        """取这个会话里用户说过的所有话（role=user），用于“状态失忆时恢复”。"""
        try:
            messages = await self._store.list_messages(
                identity=self._identity,
                source="sales",
                conversation_id=conversation_id,
            )
        except NotFoundError:
            return []  # 会话还没有任何消息，返回空
        return [item.message for item in messages if item.role == "user"]
