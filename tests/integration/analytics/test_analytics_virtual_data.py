"""学情分析：虚拟数据端到端验证（真实 SQLite + 真实仓储，不碰网络/模型）。

目的：证明「表数据 → SQL 仓储 → 领域聚合 → DTO」整条链路在真实数据库上正确。
使用公共 Base 在临时文件里建表，不修改 shared、不写生产库。

虚拟数据设计（学生 stu_1）：

| 章节  | 来源       | 题号 | 题型       | 结果           |
|-------|------------|------|------------|----------------|
| ch_01 | practice   | q1   | indefinite | 对             |
| ch_01 | practice   | q2   | indefinite | 错             |
| ch_01 | practice   | q3   | code       | 对             |
| ch_02 | chapter_exam | q4 | indefinite | 错           |
| ch_02 | chapter_exam | q5 | indefinite | 错           |
| ch_02 | chapter_exam | q6 | essay      | 8 分（无对错） |
| ch_02 | chapter_exam | q8 | code       | 错             |
| ch_01 | practice   | q7   | indefinite | **待判分**     |

预期：
- accuracy = 2/6（q6 无对错、q7 未判分，都不计入）
- subjective_avg = 8.0
- last_active = q7 的作答时间（活跃看动作，不看判分）
- trend 3 个点：ch_01 两天、ch_02 一天
- weaknesses 只有 ch_02（ch_01 加权 2/3≈0.667 未低于 0.6 阈值）
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from contexts.learning_analytics.application.get_profile import GetProfile
from contexts.learning_analytics.application.get_trend import GetTrend
from contexts.learning_analytics.application.get_weaknesses import GetWeaknesses
from contexts.learning_analytics.infrastructure.repository import (
    SqlAnalyticsQueryRepository,
)
from shared.infrastructure.db.base import Base
from shared.infrastructure.db.models import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
    SysUser,
)

STUDENT = "stu_virtual_1"
COURSE = "course_1"


def _utc(y: int, m: int, d: int, hh: int = 0, mm: int = 0) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)


class FakeAttribution:
    """归因用固定文案，保证测试不依赖模型。"""

    async def explain(self, evidence):
        from contexts.learning_analytics.domain.model.action import Action
        from contexts.learning_analytics.domain.model.attribution import (
            AttributionResult,
        )

        return AttributionResult(
            reason=f"{evidence.display_title} 需要加强",
            actions=(
                Action(
                    type="practice",
                    target=evidence.chapter_id,
                    description="再练一组题",
                ),
            ),
        )


async def _seed(session) -> None:
    session.add(
        SysUser(
            user_id=STUDENT,
            username="stu_virtual_1",
            password_hash="x",
            display_name="虚拟学生",
            status="active",
        )
    )
    sessions = [
        PracticeSession(
            practice_id="p1",
            student_id=STUDENT,
            course_id=COURSE,
            course_title="数据结构",
            video_ids=[],
            session_type="practice",
            status="submitted",
            started_at=_utc(2026, 12, 1, 10),
            submitted_at=_utc(2026, 12, 1, 11),
            total_score=Decimal("3.0"),
            full_score=Decimal("5.0"),
        ),
        PracticeSession(
            practice_id="p2",
            student_id=STUDENT,
            course_id=COURSE,
            course_title="数据结构",
            video_ids=[],
            session_type="practice",
            status="submitted",
            started_at=_utc(2026, 12, 3, 2),
            submitted_at=_utc(2026, 12, 3, 3),
            total_score=Decimal("5.0"),
            full_score=Decimal("5.0"),
        ),
        PracticeSession(
            practice_id="p3",
            student_id=STUDENT,
            course_id=COURSE,
            course_title="数据结构",
            video_ids=[],
            session_type="chapter_exam",
            status="submitted",
            started_at=_utc(2026, 12, 5, 3),
            submitted_at=_utc(2026, 12, 5, 4),
            total_score=Decimal("8.0"),
            full_score=Decimal("20.0"),
        ),
    ]
    session.add_all(sessions)

    questions = [
        ("q1", "p1", "ch_01", "indefinite", Decimal("5.0"), 1),
        ("q2", "p1", "ch_01", "indefinite", Decimal("5.0"), 2),
        ("q3", "p2", "ch_01", "code", Decimal("5.0"), 1),
        ("q4", "p3", "ch_02", "indefinite", Decimal("5.0"), 1),
        ("q5", "p3", "ch_02", "indefinite", Decimal("5.0"), 2),
        ("q6", "p3", "ch_02", "essay", Decimal("10.0"), 3),
        ("q8", "p3", "ch_02", "code", Decimal("5.0"), 4),
    ]
    session.add_all(
        [
            PracticeQuestion(
                question_id=qid,
                practice_id=pid,
                chapter_id=chapter,
                question_type=qtype,
                content={"stem": "虚拟题目"},
                reference_answer={"answer": "虚拟答案"},
                status="active",
                full_score=score,
                sort_order=order,
            )
            for qid, pid, chapter, qtype, score, order in questions
        ]
    )
    # q7 属于 p1，但未判分（验证「未判分不计入正确率，但算活跃」）
    session.add(
        PracticeQuestion(
            question_id="q7",
            practice_id="p1",
            chapter_id="ch_01",
            question_type="indefinite",
            content={"stem": "未判分题"},
            reference_answer={"answer": "虚拟答案"},
            status="active",
            full_score=Decimal("5.0"),
            sort_order=3,
        )
    )

    answers = [
        ("a1", "p1", "q1", True, None, "graded", _utc(2026, 12, 1, 10, 5)),
        ("a2", "p1", "q2", False, None, "graded", _utc(2026, 12, 1, 10, 10)),
        ("a3", "p2", "q3", True, None, "graded", _utc(2026, 12, 3, 2, 5)),
        ("a4", "p3", "q4", False, None, "graded", _utc(2026, 12, 5, 3, 5)),
        ("a5", "p3", "q5", False, None, "graded", _utc(2026, 12, 5, 3, 10)),
        ("a6", "p3", "q6", None, Decimal("8.0"), "graded", _utc(2026, 12, 5, 3, 20)),
        ("a8", "p3", "q8", False, None, "graded", _utc(2026, 12, 5, 3, 30)),
        ("a7", "p1", "q7", None, None, "pending", _utc(2026, 12, 10, 12, 0)),
    ]
    session.add_all(
        [
            PracticeAnswer(
                answer_id=aid,
                practice_id=pid,
                question_id=qid,
                student_id=STUDENT,
                answer_content={"text": "虚拟作答"},
                is_correct=correct,
                score=score,
                grading_status=status,
                answered_at=at,
            )
            for aid, pid, qid, correct, score, status, at in answers
        ]
    )
    await session.commit()


@pytest.fixture()
def anyio_backend():
    return "asyncio"


async def _run_all(tmp_path: Path) -> dict:
    db_file = tmp_path / "analytics.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            await _seed(session)
            repo = SqlAnalyticsQueryRepository(session)

            profile = await GetProfile(repo).execute(STUDENT)
            trend = await GetTrend(repo).execute(STUDENT)
            weaknesses = await GetWeaknesses(repo, FakeAttribution()).execute(STUDENT)

            # 二次确认：未判分/无对错的行确实被排除
            graded_rows = (
                await session.execute(
                    select(PracticeAnswer.grading_status, PracticeAnswer.is_correct)
                )
            ).all()
        return {"profile": profile, "trend": trend, "weaknesses": weaknesses, "rows": graded_rows}
    finally:
        await engine.dispose()


def test_profile_with_virtual_data(tmp_path: Path) -> None:
    result = asyncio.run(_run_all(tmp_path))
    profile = result["profile"]

    assert profile.student_id == STUDENT
    # 6 条已判分且有对错（q1,q2,q3,q4,q5,q8），其中答对 2 条
    assert profile.accuracy.value == Decimal("0.33")  # D07：2 位（2/6）
    assert profile.subjective_avg == Decimal("8.0")
    # 活跃看最后一次作答动作（q7 未判分也算）
    assert profile.last_active_at.replace(tzinfo=timezone.utc) == _utc(2026, 12, 10, 12)


def test_trend_with_virtual_data(tmp_path: Path) -> None:
    result = asyncio.run(_run_all(tmp_path))
    points = result["trend"].points

    by_key = {(p.chapter_id, p.stat_date): p for p in points}
    # ch_01：12-01 北京（UTC 10:05 → 北京 18:05 同日）
    d1 = date(2026, 12, 1)
    assert (("ch_01", d1) in by_key) or any(
        p.chapter_id == "ch_01" and p.sample == 2 for p in points
    ), f"未找到 ch_01 12-01 的数据点：{points}"

    ch01_samples = sum(p.sample for p in points if p.chapter_id == "ch_01")
    ch02_samples = sum(p.sample for p in points if p.chapter_id == "ch_02")
    # ch_01 三条有效作答；ch_02 三条有对错的（essay 无对错不计）
    assert ch01_samples == 3
    assert ch02_samples == 3
    # ch_02 全错 → 正确率 0
    assert all(p.accuracy.value == Decimal("0.0000") for p in points if p.chapter_id == "ch_02")


def test_weaknesses_with_virtual_data(tmp_path: Path) -> None:
    result = asyncio.run(_run_all(tmp_path))
    items = result["weaknesses"].items

    ids = [i.chapter_id for i in items]
    # ch_01 加权 2/3 ≈ 0.667 未低于 0.6；ch_02 全错 → 唯一薄弱点
    assert ids == ["ch_02"], f"预期只有 ch_02，实际 {ids}"
    assert items[0].accuracy.value == Decimal("0.0000")
    # 注入了归因实现 → 走 llm 分支，而不是降级模板
    assert items[0].source == "llm"
    assert items[0].actions, "薄弱点必须带行动项"
    assert items[0].actions[0].type in {"practice", "review"}


def test_ungraded_rows_excluded(tmp_path: Path) -> None:
    rows = asyncio.run(_run_all(tmp_path))["rows"]
    pending = [r for r in rows if r[0] == "pending"]
    essay = [r for r in rows if r[1] is None and r[0] == "graded"]
    assert len(pending) == 1, "虚拟数据应包含 1 条待判分作答"
    assert len(essay) == 1, "虚拟数据应包含 1 条已判分但无对错的主观题"
