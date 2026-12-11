import asyncio
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from shared.common.exception.errors import ForbiddenError
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.conversation import ConversationIdentity, ConversationStore
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import SysUser
from shared.infrastructure.db.session import create_engine


@pytest.fixture
async def store(tmp_path):
    engine = create_engine(
        Settings(_env_file=None, database_url=f"sqlite+aiosqlite:///{tmp_path/'conversation.db'}")
    )
    async with engine.begin() as c:
        await c.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s, transaction(s):
        user = SysUser(username="user")
        s.add(user)
        await s.flush()
        user_id = user.user_id
    yield ConversationStore(factory), ConversationIdentity(user_id=user_id), factory
    await engine.dispose()


async def test_identity_source_order_pagination(store):
    service, owner, factory = store
    first = await service.append_message(identity=owner, source="sales", role="user", message="one")
    second = await service.append_message(
        identity=owner,
        source="sales",
        role="assistant",
        message="two",
        conversation_id=first.conversation_id,
    )
    assert first.sequence_no == 1 and second.sequence_no == 2
    assert [
        m.message
        for m in await service.list_messages(
            identity=owner, source="sales", conversation_id=first.conversation_id
        )
    ] == ["one", "two"]
    assert [
        m.sequence_no
        for m in await service.list_messages(
            identity=owner,
            source="sales",
            conversation_id=first.conversation_id,
            limit=1,
            after_sequence=1,
        )
    ] == [2]
    visitor = ConversationIdentity(visitor_id=str(uuid4()))
    for identity, source in ((visitor, "sales"), (owner, "teaching")):
        with pytest.raises(ForbiddenError):
            await service.list_messages(
                identity=identity, source=source, conversation_id=first.conversation_id
            )
        with pytest.raises(ForbiddenError):
            await service.append_message(
                identity=identity,
                source=source,
                role="user",
                message="bad",
                conversation_id=first.conversation_id,
            )
    anon = await service.append_message(
        identity=visitor, source="teaching", role="user", message="anonymous"
    )
    assert len(await service.list_conversations(identity=visitor, source="teaching")) == 1
    assert await service.list_conversations(identity=owner, source="teaching") == []
    with pytest.raises(ForbiddenError):
        await service.list_messages(
            identity=owner, source="teaching", conversation_id=anon.conversation_id
        )
    async with factory() as s, transaction(s):
        user = await s.get(SysUser, owner.user_id)
        user.status = "disabled"
    with pytest.raises(ForbiddenError):
        await service.list_messages(
            identity=owner, source="sales", conversation_id=first.conversation_id
        )


async def test_concurrent_first_and_followup_messages(store):
    service, owner, _ = store
    conversation_id = str(uuid4())
    results = await asyncio.gather(
        *(
            service.append_message(
                identity=owner,
                source="sales",
                role="user",
                message=str(i),
                conversation_id=conversation_id,
            )
            for i in range(12)
        )
    )
    assert sorted(m.sequence_no for m in results) == list(range(1, 13))
    messages = await service.list_messages(
        identity=owner, source="sales", conversation_id=conversation_id
    )
    assert [m.sequence_no for m in messages] == list(range(1, 13))
    assert len({m.message_id for m in messages}) == 12


async def test_invalid_identity_and_message_inputs(store):
    from shared.common.exception.errors import ValidationError

    service, owner, _ = store
    for value in (None, 123, [], "not-uuid"):
        with pytest.raises(ValidationError):
            ConversationIdentity(visitor_id=value)
    for overrides in (
        {"source": []},
        {"role": []},
        {"message": " "},
        {"source_refs": float("nan")},
        {"conversation_id": 123},
    ):
        arguments = dict(identity=owner, source="sales", role="user", message="hi")
        with pytest.raises(ValidationError):
            await service.append_message(**(arguments | overrides))
