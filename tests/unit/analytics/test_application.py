"""用例层：用 Fake 端口验证编排与降级。

测试用 asyncio.run 包裹，不依赖 pytest-asyncio（本地环境未安装该插件，
CI 侧 asyncio_mode=auto 同样能跑）。
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from decimal import Decimal

from contexts.learning_analytics.application.config import DEFAULT_CONFIG
from contexts.learning_analytics.application.get_profile import GetProfile
from contexts.learning_analytics.application.get_trend import GetTrend
from contexts.learning_analytics.application.get_weaknesses import GetWeaknesses
from contexts.learning_analytics.domain.model.attribution import AttributionResult
from contexts.learning_analytics.domain.model.rows import AnswerRow


class FakeRepository:
    def __init__(self, answers: "list[AnswerRow]") -> None:
        self._answers = answers

    async def overall_stat(self, student_id: str) -> "tuple[int, int]":
        graded = [a for a in self._answers if a.is_correct is not None]
        correct = [a for a in graded if a.is_correct]
        return len(graded), len(correct)

    async def subjective_average(self, student_id: str) -> "Decimal | None":
        return Decimal("7.5") if self._answers else None

    async def last_answer_at(self, student_id: str) -> "datetime | None":
        return max((a.answered_at for a in self._answers), default=None)

    async def answers(self, student_id: str, since: "date | None" = None):
        if since is None:
            return list(self._answers)
        return [a for a in self._answers if a.answered_at.date() >= since]


def _answer(chapter_id, correct, question_type="indefinite", session_type="practice"):
    return AnswerRow(
        chapter_id=chapter_id,
        chapter_title=None,
        question_type=question_type,
        session_type=session_type,
        is_correct=correct,
        score=None,
        answered_at=datetime(2026, 12, 1, 2, 0),
    )


class RaisingAttribution:
    async def explain(self, evidence):
        raise TimeoutError("llm timeout")


class GoodAttribution:
    async def explain(self, evidence):
        return AttributionResult(reason="该章失分集中在代码填空。", actions=())


def test_get_profile_returns_accuracy_and_average() -> None:
    repo = FakeRepository([_answer("c1", True), _answer("c1", False)])
    profile = asyncio.run(GetProfile(repo).execute("stu_1"))
    assert profile.accuracy.value == Decimal("0.5000")
    assert profile.subjective_avg == Decimal("7.5")


def test_get_profile_on_empty_student() -> None:
    profile = asyncio.run(GetProfile(FakeRepository([])).execute("stu_empty"))
    assert profile.accuracy.is_empty
    assert profile.subjective_avg is None
    assert profile.last_active_at is None


def test_get_trend_builds_sparse_points() -> None:
    repo = FakeRepository([_answer("c1", True), _answer("c2", False)])
    trend = asyncio.run(GetTrend(repo).execute("stu_1", today=date(2026, 12, 2)))
    assert len(trend.points) == 2
    assert trend.points[0].sample == 1


def test_get_trend_respects_window() -> None:
    """90 天窗口外的作答不进入趋势。"""
    old = AnswerRow("c1", None, "indefinite", "practice", True, None, datetime(2025, 1, 1))
    repo = FakeRepository([old])
    trend = asyncio.run(GetTrend(repo).execute("stu_1", today=date(2026, 12, 1)))
    assert trend.points == ()


def test_weaknesses_lists_only_below_threshold_sorted() -> None:
    answers = [
        # c1: 练习 2/10 + 考试 2/4 -> 加权 (2*1+2*2)/(10*1+4*2) = 6/18
        *[_answer("c1", i < 2) for i in range(10)],
        *[_answer("c1", i < 2, session_type="chapter_exam") for i in range(4)],
        # c2: 全对，不应入选
        *[_answer("c2", True) for _ in range(5)],
        # c3: 0/5 最差，应排第一
        *[_answer("c3", False) for _ in range(5)],
    ]
    repo = FakeRepository(answers)
    report = asyncio.run(
        GetWeaknesses(repo, RaisingAttribution()).execute("stu_1")
    )
    assert [w.chapter_id for w in report.items] == ["c3", "c1"]


def test_llm_failure_falls_back() -> None:
    repo = FakeRepository([_answer("c1", False) for _ in range(5)])
    report = asyncio.run(GetWeaknesses(repo, RaisingAttribution()).execute("stu_1"))
    assert report.items[0].source == "fallback"
    assert "建议复习" in report.items[0].reason
    assert len(report.items[0].actions) == DEFAULT_CONFIG.max_actions_per_weakness


def test_llm_success_is_used() -> None:
    repo = FakeRepository([_answer("c1", False) for _ in range(5)])
    report = asyncio.run(GetWeaknesses(repo, GoodAttribution()).execute("stu_1"))
    assert report.items[0].source == "llm"
    assert report.items[0].reason == "该章失分集中在代码填空。"


def test_no_weakness_returns_empty_report() -> None:
    repo = FakeRepository([_answer("c1", True) for _ in range(5)])
    report = asyncio.run(GetWeaknesses(repo, GoodAttribution()).execute("stu_1"))
    assert report.items == ()
