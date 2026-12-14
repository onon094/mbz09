"""二期读部分（FR-030 文档）与三期读部分（FR-033 练习记录）用例测试。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from contexts.admin_console.application.authorize import (
    PERM_DOCUMENT_READ,
    PERM_PRACTICE_READ,
)
from contexts.admin_console.application.documents import ListDocuments
from contexts.admin_console.application.practice_records import (
    GetPracticeAnswers,
    ListPracticeSessions,
)
from contexts.admin_console.domain.error import PermissionDeniedError
from contexts.admin_console.domain.models import (
    AnswerDetail,
    DocumentSummary,
    PracticeSessionSummary,
)

NOW = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)


class FakeDocumentRepo:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def list_documents(self, *, course_id, status, page, page_size):
        self.calls.append(
            {"course_id": course_id, "status": status, "page": page, "page_size": page_size}
        )
        return [
            DocumentSummary(
                document_id="doc1",
                course_id="c1",
                title="Python 基础",
                file_type="md",
                version=2,
                status="ready",
                chunk_count=12,
                indexed_at=NOW,
                error_message=None,
                created_at=NOW,
                updated_at=NOW,
            )
        ], 1


class FakePracticeRepo:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def list_sessions(self, *, student_id, course_id, session_type, page, page_size):
        self.calls.append(
            {
                "student_id": student_id,
                "course_id": course_id,
                "session_type": session_type,
                "page": page,
                "page_size": page_size,
            }
        )
        return [
            PracticeSessionSummary(
                practice_id="p1",
                student_id="stu_1",
                course_id="c1",
                course_title="数据结构",
                session_type="practice",
                status="submitted",
                started_at=NOW,
                submitted_at=NOW,
                total_score=8.0,
                full_score=10.0,
                answered_count=5,
                correct_count=4,
            )
        ], 1

    async def get_session_answers(self, practice_id):
        return [
            AnswerDetail(
                question_id="q1",
                question_type="indefinite",
                chapter_id="ch_01",
                full_score=5.0,
                is_correct=True,
                score=None,
                grading_status="graded",
                feedback=None,
                answered_at=NOW,
            )
        ]


# ---------------------------------------------------------------- 文档
def test_documents_require_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(ListDocuments(FakeDocumentRepo()).execute(granted=frozenset()))


def test_documents_pass_filters() -> None:
    repo = FakeDocumentRepo()
    page = asyncio.run(
        ListDocuments(repo).execute(
            granted=frozenset({PERM_DOCUMENT_READ}),
            course_id="c1",
            status="ready",
            page_size=10,
        )
    )
    assert page.total == 1
    assert page.items[0].status == "ready"
    assert repo.calls[0]["course_id"] == "c1"
    assert repo.calls[0]["status"] == "ready"


# ---------------------------------------------------------------- 练习记录
def test_sessions_require_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(ListPracticeSessions(FakePracticeRepo()).execute(granted=frozenset()))


def test_sessions_pass_filters_and_clamp() -> None:
    repo = FakePracticeRepo()
    page = asyncio.run(
        ListPracticeSessions(repo).execute(
            granted=frozenset({PERM_PRACTICE_READ}),
            student_id="stu_1",
            session_type="practice",
            page_size=500,
        )
    )
    assert page.page_size == 100
    assert page.items[0].answered_count == 5
    assert page.items[0].correct_count == 4
    assert repo.calls[0]["student_id"] == "stu_1"


def test_answers_require_permission() -> None:
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            GetPracticeAnswers(FakePracticeRepo()).execute(
                granted=frozenset(), practice_id="p1"
            )
        )


def test_answers_return_details() -> None:
    answers = asyncio.run(
        GetPracticeAnswers(FakePracticeRepo()).execute(
            granted=frozenset({PERM_PRACTICE_READ}), practice_id="p1"
        )
    )
    assert len(answers) == 1
    assert answers[0].question_id == "q1"
    assert answers[0].is_correct is True
