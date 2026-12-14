"""FR-027 题目列表用例测试 + 会话来源必填约束。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from contexts.admin_console.application.authorize import (
    PERM_CONVERSATION_READ,
    PERM_QUESTION_READ,
)
from contexts.admin_console.application.conversations import ListConversations
from contexts.admin_console.application.questions import ListQuestions
from contexts.admin_console.domain.error import InvalidFilterError, PermissionDeniedError
from contexts.admin_console.domain.models import QuestionSummary

NOW = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)


class FakeQuestionRepo:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def list_questions(self, *, question_type, status, page, page_size):
        self.calls.append(
            {
                "question_type": question_type,
                "status": status,
                "page": page,
                "page_size": page_size,
            }
        )
        return [
            QuestionSummary(
                question_id="q1",
                practice_id="p1",
                video_id="v1",
                chapter_id="ch_01",
                question_type="indefinite",
                status="active",
                full_score=5.0,
                created_at=NOW,
            )
        ], 1


class FakeConversationRepo:
    async def list_conversations(self, **kwargs):
        return [], 0

    async def get_conversation(self, conversation_id):
        return []

    async def source_of(self, conversation_id):
        return None


# ---------------------------------------------------------------- 题目
def test_questions_require_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(ListQuestions(FakeQuestionRepo()).execute(granted=frozenset()))


def test_questions_pass_filters_and_clamp() -> None:
    repo = FakeQuestionRepo()
    page = asyncio.run(
        ListQuestions(repo).execute(
            granted=frozenset({PERM_QUESTION_READ}),
            question_type="code",
            status="active",
            page=2,
            page_size=999,
        )
    )
    assert page.page_size == 100
    assert page.items[0].question_id == "q1"
    assert repo.calls[0] == {
        "question_type": "code",
        "status": "active",
        "page": 2,
        "page_size": 100,
    }


# ---------------------------------------------------------------- 会话来源必填
def test_conversation_source_optional_means_all() -> None:
    """2026-12-14 起 source 可省略=全部来源。

    后台只有一个 admin:conversation:read 权限，不存在「来源级」细分权限；
    此前强制 source 导致前端「全部」视图直接 422，属于契约过严。
    """
    page = asyncio.run(
        ListConversations(FakeConversationRepo()).execute(
            granted=frozenset({PERM_CONVERSATION_READ}), source=None
        )
    )
    assert page.total == 0


def test_conversation_source_must_be_known() -> None:
    with pytest.raises(InvalidFilterError):
        asyncio.run(
            ListConversations(FakeConversationRepo()).execute(
                granted=frozenset({PERM_CONVERSATION_READ}), source="admin"
            )
        )


def test_conversation_valid_source_passes() -> None:
    page = asyncio.run(
        ListConversations(FakeConversationRepo()).execute(
            granted=frozenset({PERM_CONVERSATION_READ}), source="sales"
        )
    )
    assert page.total == 0
