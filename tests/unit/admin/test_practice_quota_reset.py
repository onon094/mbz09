"""重置学员今日练习/考试次数的应用层用例测试。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from contexts.admin_console.application.authorize import PERM_QUESTION_READ
from contexts.admin_console.application.practice_quota import ResetPracticeQuota
from contexts.admin_console.domain.error import InvalidFilterError, PermissionDeniedError

# 北京时间 2026-12-16 00:30；用于验证限额自然日按 Asia/Shanghai 划分。
NOW = datetime(2026, 12, 15, 16, 30, tzinfo=timezone.utc)


class FakeQuotaRepository:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def reset_student_quota(self, **kwargs) -> int:
        self.calls.append(kwargs)
        return 2 if kwargs["session_type"] == "practice" else 1


class FakeAuditLog:
    def __init__(self) -> None:
        self.appended: list[dict] = []

    async def append(self, **kwargs) -> None:
        self.appended.append(kwargs)


def test_reset_quota_requires_question_read_permission() -> None:
    repository = FakeQuotaRepository()
    with pytest.raises(PermissionDeniedError):
        asyncio.run(
            ResetPracticeQuota(repository).execute(
                granted=frozenset(),
                student_id="student-1",
                operator_id="operator-1",
                now=NOW,
            )
        )
    assert repository.calls == []


def test_reset_quota_uses_shanghai_natural_day_and_audits() -> None:
    repository = FakeQuotaRepository()
    audit = FakeAuditLog()
    result = asyncio.run(
        ResetPracticeQuota(repository, audit).execute(
            granted=frozenset({PERM_QUESTION_READ}),
            student_id=" student-1 ",
            operator_id="operator-1",
            now=NOW,
        )
    )

    assert result.student_id == "student-1"
    assert result.quota_date == "2026-12-16"
    assert [(item.session_type, item.used_before) for item in result.items] == [
        ("practice", 2),
        ("chapter_exam", 1),
    ]
    assert len(repository.calls) == 2
    assert repository.calls[0]["day_start"] == datetime(2026, 12, 15, 16, tzinfo=timezone.utc)
    assert repository.calls[0]["day_end"] == datetime(2026, 12, 16, 16, tzinfo=timezone.utc)
    assert repository.calls[0]["reset_at"] == NOW
    assert [call["session_type"] for call in repository.calls] == ["practice", "chapter_exam"]
    assert len(audit.appended) == 1
    assert audit.appended[0]["action"] == "practice.quota.reset"
    assert audit.appended[0]["target_type"] == "sys_user"
    assert audit.appended[0]["before"]["used_before"] == {"practice": 2, "chapter_exam": 1}


def test_reset_quota_rejects_empty_student_id() -> None:
    repository = FakeQuotaRepository()
    with pytest.raises(InvalidFilterError):
        asyncio.run(
            ResetPracticeQuota(repository).execute(
                granted=frozenset({PERM_QUESTION_READ}),
                student_id="   ",
                operator_id="operator-1",
                now=NOW,
            )
        )
    assert repository.calls == []
