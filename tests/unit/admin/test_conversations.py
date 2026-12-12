"""FR-029 会话查看用例测试。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from contexts.admin_console.application.authorize import PERM_CONVERSATION_READ
from contexts.admin_console.application.conversations import (
    GetConversation,
    ListConversations,
)
from contexts.admin_console.domain.error import InvalidFilterError, PermissionDeniedError
from contexts.admin_console.domain.models import (
    ConversationMessageView,
    ConversationSummary,
)

NOW = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)


class FakeConversationRepo:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def list_conversations(
        self, *, source, user_id, date_from, date_to, page, page_size
    ):
        self.calls.append(
            {
                "source": source,
                "user_id": user_id,
                "date_from": date_from,
                "date_to": date_to,
                "page": page,
                "page_size": page_size,
            }
        )
        return [
            ConversationSummary(
                conversation_id="conv_1",
                source="sales",
                user_id="stu_1",
                visitor_id=None,
                message_count=4,
                first_at=NOW,
                last_at=NOW,
            )
        ], 1

    async def get_conversation(self, conversation_id):
        return [
            ConversationMessageView(
                message_id="m1",
                role="user",
                message="我想学 Python",
                course_id=None,
                source_refs=None,
                sequence_no=1,
                create_time=NOW,
            ),
            ConversationMessageView(
                message_id="m2",
                role="assistant",
                message="你有编程基础吗？",
                course_id=None,
                source_refs=None,
                sequence_no=2,
                create_time=NOW,
            ),
        ]

    async def source_of(self, conversation_id):
        return "teaching"


def test_list_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(ListConversations(FakeConversationRepo()).execute(granted=frozenset()))


def test_list_passes_filters_and_clamps_page_size() -> None:
    repo = FakeConversationRepo()
    page = asyncio.run(
        ListConversations(repo).execute(
            granted=frozenset({PERM_CONVERSATION_READ}),
            source="teaching",
            user_id="stu_1",
            page=2,
            page_size=500,
        )
    )
    assert page.page_size == 100
    assert page.items[0].conversation_id == "conv_1"
    assert repo.calls[0]["source"] == "teaching"
    assert repo.calls[0]["user_id"] == "stu_1"
    assert repo.calls[0]["page"] == 2


def test_list_rejects_invalid_source() -> None:
    with pytest.raises(InvalidFilterError):
        asyncio.run(
            ListConversations(FakeConversationRepo()).execute(
                granted=frozenset({PERM_CONVERSATION_READ}), source="admin"
            )
        )


def test_detail_returns_messages_in_sequence_order() -> None:
    detail = asyncio.run(
        GetConversation(FakeConversationRepo()).execute(
            granted=frozenset({PERM_CONVERSATION_READ}), conversation_id="conv_1"
        )
    )
    assert detail.conversation_id == "conv_1"
    assert detail.source == "teaching"
    assert [m.sequence_no for m in detail.messages] == [1, 2]


def test_detail_requires_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            GetConversation(FakeConversationRepo()).execute(
                granted=frozenset(), conversation_id="conv_1"
            )
        )
