"""会话仓储：把每轮问答写进 conversation_message（source=sales），复用公共 ConversationStore。"""

from shared.common.exception.errors import NotFoundError
from shared.infrastructure.conversation import ConversationIdentity, ConversationStore


class ConversationRepository:
    """包装公共 ConversationStore，固定 source=sales。身份在构造时注入。

    身份来自公共 get_current_identity：
    - 登录用户：验签 Bearer Token；
    - sales 匿名访客：免 Token，用 X-Visitor-Id 头或 Cookie 生成的访客标识。
    """

    def __init__(self, conversation_store: ConversationStore, identity: ConversationIdentity) -> None:
        self._store = conversation_store
        self._identity = identity

    async def append_message(
        self,
        *,
        role: str,
        message: str,
        conversation_id: str,
        source_refs: list | None = None,
    ) -> str | None:
        """追加一条会话消息（user 或 assistant），返回 message_id。

        参数：
            source_refs 可选的上下文（FR-006 的“意向方向/岗位”）。
                        我们把它写成 list（如 [{"type": "sales_intent_context", ...}]），
                        共享会话表用 JSON 字段 source_refs 原样保存；
                        不传就是 None（没选过方向时）。
        """
        item = await self._store.append_message(
            identity=self._identity,
            source="sales",
            role=role,
            message=message,
            conversation_id=conversation_id,
            source_refs=source_refs,
        )
        return getattr(item, "message_id", None)

    async def list_recent_messages(self, conversation_id: str, limit: int = 6) -> list[dict]:
        """取最近 N 条消息（含助手回复），用于意图识别与话术生成的上下文。

        只读一次分页：sales 侧上下文不需要回溯整段历史，最近 6 条足够判断
        「这句是接着上一轮在问什么」。读失败时返回空列表，不阻断对话。
        """
        try:
            items = await self._store.list_messages(
                identity=self._identity,
                source="sales",
                conversation_id=conversation_id,
                limit=max(1, min(limit, 20)),
            )
        except NotFoundError:
            return []  # 新会话还没建头，等价于没有历史
        except Exception:  # noqa: BLE001 - 上下文缺失只能降级，不能影响回复
            return []
        return [
            {"role": item.role, "message": item.message}
            for item in items
            if getattr(item, "role", None) in {"user", "assistant"}
        ]

    async def list_user_messages(self, conversation_id: str) -> list[str]:
        """取这个会话里用户说过的所有话（role=user），用于“状态失忆时恢复”。

        分页读完整个会话：公共 ConversationStore 单次最多返回 100 条，
        所以用“最后一条的序号”当游标，一页一页往后读，直到读完为止。

        为什么要读完：会话超过 50 条消息时，以前只读最早 50 条，
        用户更早做的方向选择会被丢掉，恢复出的状态就不对了。
        """
        user_messages: list[str] = []
        after_sequence = 0  # 从序号 1 开始往后读（after_sequence 是“大于这个序号”）
        try:
            while True:
                batch = await self._store.list_messages(
                    identity=self._identity,
                    source="sales",
                    conversation_id=conversation_id,
                    limit=100,            # 一次最多读 100 条
                    after_sequence=after_sequence,
                )
                if not batch:
                    break  # 没有更多消息了
                for item in batch:
                    if item.role == "user":
                        user_messages.append(item.message)
                # 用这一批最后一条的序号当游标，下次从它后面继续读
                after_sequence = batch[-1].sequence_no
                if len(batch) < 100:
                    break  # 这一批不满 100 条，说明已经是最后一批了
        except NotFoundError:
            return []  # 会话还没有任何消息，返回空
        return user_messages
