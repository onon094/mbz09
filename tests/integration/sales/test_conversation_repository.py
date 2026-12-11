"""测试：ConversationRepository 写会话记录（source=sales）。"""

from uuid import uuid4

from contexts.sales_assistant.infrastructure.conversation_repository import ConversationRepository
from shared.infrastructure.conversation import ConversationIdentity, ConversationStore


async def test_append_two_messages(sales_session_factory):
    """一轮问答落 user + assistant 两条，source=sales，序号递增。"""
    identity = ConversationIdentity(visitor_id=str(uuid4()))
    store = ConversationStore(sales_session_factory)
    repo = ConversationRepository(store, identity)

    conversation_id = str(uuid4())
    await repo.append_message(role="user", message="我想学编程", conversation_id=conversation_id)
    await repo.append_message(
        role="assistant", message="你想学哪个方向？", conversation_id=conversation_id
    )

    messages = await store.list_messages(
        identity=identity, source="sales", conversation_id=conversation_id
    )
    assert [item.role for item in messages] == ["user", "assistant"]
    assert [item.message for item in messages] == ["我想学编程", "你想学哪个方向？"]
    assert all(item.source == "sales" for item in messages)
    assert [item.sequence_no for item in messages] == [1, 2]


async def test_list_user_messages(sales_session_factory):
    """能读回这个会话里用户说过的所有话（role=user）。"""
    identity = ConversationIdentity(visitor_id=str(uuid4()))
    store = ConversationStore(sales_session_factory)
    repo = ConversationRepository(store, identity)

    conversation_id = str(uuid4())
    await repo.append_message(role="user", message="我想学编程", conversation_id=conversation_id)
    await repo.append_message(role="assistant", message="你想学哪个方向？", conversation_id=conversation_id)
    await repo.append_message(role="user", message="后端开发", conversation_id=conversation_id)

    assert await repo.list_user_messages(conversation_id) == ["我想学编程", "后端开发"]


async def test_list_user_messages_unknown_conversation(sales_session_factory):
    """会话不存在时返回空列表（不报错）。"""
    identity = ConversationIdentity(visitor_id=str(uuid4()))
    store = ConversationStore(sales_session_factory)
    repo = ConversationRepository(store, identity)

    assert await repo.list_user_messages(str(uuid4())) == []
