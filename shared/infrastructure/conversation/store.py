"""公共会话持久化。仅负责身份隔离、顺序、分页，不编排客服/助教业务。"""

import asyncio
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError, OperationalError

from shared.common.exception.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from shared.common.util.data import json_dumps, json_loads
from shared.common.util.ids import new_uuid
from shared.infrastructure.db.models import ConversationMessage, SysUser


@dataclass(frozen=True)
class ConversationIdentity:
    """登录身份由服务端认证构造；sales匿名访客按公共依赖的授权例外建立。"""

    user_id: str | None = None
    visitor_id: str | None = None

    def __post_init__(self):
        if bool(self.user_id) == bool(self.visitor_id):
            raise ValidationError("会话身份必须是登录用户或匿名访客之一")
        try:
            value = self.user_id or self.visitor_id
            if not isinstance(value, str):
                raise ValueError("UUID must be a string")
            canonical = str(UUID(value))
            object.__setattr__(self, "user_id" if self.user_id else "visitor_id", canonical)
        except (ValueError, TypeError) as exc:
            raise ValidationError("会话身份必须是本地 UUID") from exc


class ConversationStore:
    """每次操作使用统一工厂创建隔离 Session；append 自己拥有仅消息的事务。

    不与调用方的 CRM 等业务事务混用；需要跨操作原子性时先确定用例事务契约。
    SQLite 在读取序号前 BEGIN IMMEDIATE；MySQL 锁定首消息，唯一约束作最终保障。
    """

    def __init__(self, session_factory):
        self.session_factory = session_factory

    async def _check_identity(self, session, identity):
        if not isinstance(identity, ConversationIdentity):
            raise ForbiddenError("缺少已验证的会话身份")
        if identity.user_id:
            user = await session.get(SysUser, identity.user_id)
            if user is None or user.status != "active":
                raise ForbiddenError("用户不存在或已停用")

    @staticmethod
    def _source(source):
        if not isinstance(source, str) or source not in {"sales", "teaching"}:
            raise ValidationError("会话来源无效")

    @staticmethod
    def _conversation_id(value):
        try:
            if not isinstance(value, str):
                raise ValueError("UUID must be a string")
            return str(UUID(value))
        except (ValueError, TypeError) as exc:
            raise ValidationError("conversation_id 必须是 UUID") from exc

    async def _head(self, session, conversation_id, identity, source, *, lock=False):
        query = (
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.sequence_no)
            .limit(1)
        )
        if lock:
            query = query.with_for_update()
        head = await session.scalar(query)
        if head and (
            head.user_id != identity.user_id
            or head.visitor_id != identity.visitor_id
            or head.source != source
        ):
            raise ForbiddenError("无权访问该会话或会话来源不一致")
        return head

    async def append_message(
        self,
        *,
        identity,
        source,
        role,
        message,
        conversation_id=None,
        course_id=None,
        source_refs=None,
        answer_type=None,
    ):
        self._source(source)
        if answer_type is not None and answer_type not in {"grounded", "not_found", "degraded"}:
            raise ValidationError("answer_type 无效")
        if (
            not isinstance(role, str)
            or role not in {"user", "assistant"}
            or not isinstance(message, str)
            or not message.strip()
        ):
            raise ValidationError("消息角色或正文无效")
        try:
            source_refs = json_loads(json_dumps(source_refs))
        except (TypeError, ValueError) as exc:
            raise ValidationError("source_refs 必须可以序列化为 JSON") from exc
        conversation_id = conversation_id or new_uuid()
        conversation_id = self._conversation_id(conversation_id)
        for attempt in range(3):
            try:
                async with self.session_factory() as session:
                    # 开始前未读写该 Session，因此不会覆盖其他业务的事务。
                    if session.bind.dialect.name == "sqlite":
                        await session.execute(text("BEGIN IMMEDIATE"))
                    await self._check_identity(session, identity)
                    await self._head(session, conversation_id, identity, source, lock=True)
                    sequence = await session.scalar(
                        select(func.max(ConversationMessage.sequence_no)).where(
                            ConversationMessage.conversation_id == conversation_id
                        )
                    )
                    item = ConversationMessage(
                        conversation_id=conversation_id,
                        user_id=identity.user_id,
                        visitor_id=identity.visitor_id,
                        source=source,
                        role=role,
                        message=message,
                        course_id=course_id,
                        source_refs=source_refs,
                        answer_type=answer_type,
                        sequence_no=(sequence or 0) + 1,
                    )
                    session.add(item)
                    await session.flush()
                    await session.commit()
                    return item
            except (IntegrityError, OperationalError) as exc:
                # 有限重试仅限唯一键竞争/锁竞争，不重试外键、非空或其他 SQL 错误。
                code = getattr(exc.orig, "args", (None,))[0]
                busy = (
                    "locked" in str(exc.orig).lower()
                    if session.bind.dialect.name == "sqlite"
                    else code in {1205, 1213}
                )
                duplicate = (
                    (
                        "conversation_message.conversation_id" in str(exc.orig)
                        and "conversation_message.sequence_no" in str(exc.orig)
                    )
                    if session.bind.dialect.name == "sqlite"
                    else code == 1062
                )
                if not (busy or duplicate) or attempt == 2:
                    raise ConflictError("会话写入冲突，请稍后重试") from exc
                await asyncio.sleep(0.01 * 2**attempt)
        raise AssertionError("Unreachable")

    async def list_messages(self, *, identity, source, conversation_id, limit=50, after_sequence=0):
        self._source(source)
        self._conversation_id(conversation_id)
        if not 1 <= limit <= 100 or after_sequence < 0:
            raise ValidationError("分页参数无效")
        async with self.session_factory() as session:
            await self._check_identity(session, identity)
            if not await self._head(session, conversation_id, identity, source):
                raise NotFoundError("会话不存在")
            return list(
                (
                    await session.scalars(
                        select(ConversationMessage)
                        .where(
                            ConversationMessage.conversation_id == conversation_id,
                            ConversationMessage.sequence_no > after_sequence,
                        )
                        .order_by(ConversationMessage.sequence_no)
                        .limit(limit)
                    )
                ).all()
            )

    async def list_conversations(self, *, identity, source, page=1, page_size=20):
        self._source(source)
        if page < 1 or not 1 <= page_size <= 100:
            raise ValidationError("分页参数无效")
        async with self.session_factory() as session:
            await self._check_identity(session, identity)
            owner = (
                (ConversationMessage.user_id == identity.user_id)
                if identity.user_id
                else (ConversationMessage.visitor_id == identity.visitor_id)
            )
            query = (
                select(
                    ConversationMessage.conversation_id,
                    func.max(ConversationMessage.create_time).label("last_message_time"),
                    func.count().label("message_count"),
                )
                .where(owner, ConversationMessage.source == source)
                .group_by(ConversationMessage.conversation_id)
                .order_by(
                    func.max(ConversationMessage.create_time).desc(),
                    ConversationMessage.conversation_id,
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            return [dict(row) for row in (await session.execute(query)).mappings()]

    async def delete_conversation(self, *, identity, source, conversation_id) -> int:
        self._source(source)
        canonical_id = self._conversation_id(conversation_id)
        async with self.session_factory() as session:
            await self._check_identity(session, identity)
            head = await self._head(session, canonical_id, identity, source, lock=True)
            if not head:
                raise NotFoundError("会话不存在")
            result = await session.execute(
                delete(ConversationMessage).where(
                    ConversationMessage.conversation_id == canonical_id,
                    ConversationMessage.source == source,
                )
            )
            await session.commit()
            return int(result.rowcount or 0)
