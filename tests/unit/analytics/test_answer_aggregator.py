"""作答聚合：北京时区切日、无章节过滤、分项统计。"""

from __future__ import annotations

from datetime import date, datetime

from contexts.learning_analytics.domain.model.rows import AnswerRow
from contexts.learning_analytics.domain.service.answer_aggregator import (
    bucket_by_local_date,
    local_date,
    session_stats,
    type_stats,
)


def _answer(
    chapter_id="c1",
    question_type="indefinite",
    session_type="practice",
    is_correct=True,
    answered_at=datetime(2026, 12, 1, 2, 0),
    title=None,
) -> AnswerRow:
    return AnswerRow(
        chapter_id=chapter_id,
        chapter_title=title,
        question_type=question_type,
        session_type=session_type,
        is_correct=is_correct,
        score=None,
        answered_at=answered_at,
    )


def test_local_date_shifts_utc_to_beijing() -> None:
    """UTC 16:30 = 北京时间次日 00:30，必须算到第二天。"""
    assert local_date(datetime(2026, 12, 1, 16, 30)) == date(2026, 12, 2)
    assert local_date(datetime(2026, 12, 1, 15, 30)) == date(2026, 12, 1)


def test_answers_without_chapter_are_skipped() -> None:
    answers = [_answer(chapter_id=None), _answer(chapter_id="c1")]
    rows = bucket_by_local_date(answers)
    assert len(rows) == 1
    assert rows[0].chapter_id == "c1"


def test_same_day_answers_are_summed() -> None:
    answers = [
        _answer(is_correct=True),
        _answer(is_correct=False),
        _answer(is_correct=True),
    ]
    rows = bucket_by_local_date(answers)
    assert len(rows) == 1
    assert (rows[0].total, rows[0].correct) == (3, 2)


def test_rows_are_sorted_by_date_then_chapter() -> None:
    answers = [
        _answer(chapter_id="c2", answered_at=datetime(2026, 12, 2, 1, 0)),
        _answer(chapter_id="c1", answered_at=datetime(2026, 12, 1, 1, 0)),
    ]
    rows = bucket_by_local_date(answers)
    assert [(r.stat_date, r.chapter_id) for r in rows] == [
        (date(2026, 12, 1), "c1"),
        (date(2026, 12, 2), "c2"),
    ]


def test_session_stats_group_by_session_type() -> None:
    answers = [
        _answer(session_type="practice", is_correct=True),
        _answer(session_type="practice", is_correct=False),
        _answer(session_type="chapter_exam", is_correct=False),
    ]
    stats = session_stats(answers)
    by_type = {s.session_type: (s.total, s.correct) for s in stats}
    assert by_type["practice"] == (2, 1)
    assert by_type["chapter_exam"] == (1, 0)


def test_type_stats_group_by_question_type() -> None:
    answers = [
        _answer(question_type="code", is_correct=False),
        _answer(question_type="indefinite", is_correct=True),
    ]
    stats = type_stats(answers)
    by_type = {s.question_type: (s.total, s.correct) for s in stats}
    assert by_type["code"] == (1, 0)
    assert by_type["indefinite"] == (1, 1)
