"""学情分析只读仓储（SQLAlchemy 2.0 async）。

口径集中说明（全模块只在这里定义一次，依据 docs/数据表调用说明_v0.5.md §7）：
- 有效判分：grading_status = 'graded' **且** is_correct 非空
  （「已判分且有正确性结果」；未判分或未判对错的数据不计为错误答案）
- 主观题平均分：question_type IN ('essay','scenario') 且 score 非空
- 章节归属：practice_question.chapter_id 非空（在领域层过滤）
- 章节名称：practice_question.chapter_id → 平台 getChapterVideo 的章节标题
  （`infrastructure/chapter_catalog.py` 只读解析 + 进程内缓存；拿不到就不编名字）

时间：answered_at 由 shared 的 UTCDateTime 存储（UTC）。
北京日期下界换算成 UTC 时减去 8 小时，精确对齐北京零点。
"""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.infrastructure.db.models import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
)

from ..domain.model.rows import AnswerRow
from ..domain.service.answer_aggregator import BEIJING_OFFSET

GRADED = "graded"
SUBJECTIVE_TYPES = ("essay", "scenario")

#: 分数/比率对外展示精度（D07/D08/D09 统一 2 位）。
_SCORE_PRECISION = Decimal("0.01")


def valid_judgement():
    """有效判分条件：已判分且有正确性结果（口径唯一来源）。"""
    return (
        PracticeAnswer.grading_status == GRADED,
        PracticeAnswer.is_correct.is_not(None),
    )


def beijing_day_start_utc(day: date) -> datetime:
    """北京某日 00:00 对应的 UTC 时刻。

    必须返回 timezone-aware：shared 的 UTCDateTime 在绑定参数时会拒绝
    naive datetime（见 shared/infrastructure/db/types.py）。
    """
    return datetime.combine(day, time.min, tzinfo=BEIJING_OFFSET).astimezone(timezone.utc)


class SqlAnalyticsQueryRepository:
    """AnalyticsQueryRepository 的 SQLAlchemy 实现。"""

    def __init__(self, session: AsyncSession, chapter_catalog=None) -> None:
        self._session = session
        #: 章节名解析器（平台 getChapterVideo）。不注入时标题保持空，接口层降级展示。
        self._chapter_catalog = chapter_catalog

    async def overall_stat(self, student_id: str) -> tuple[int, int]:
        stmt = select(
            func.count(PracticeAnswer.answer_id),
            func.coalesce(func.sum(cast(PracticeAnswer.is_correct, Integer)), 0),
        ).where(
            PracticeAnswer.student_id == student_id,
            *valid_judgement(),
        )
        total, correct = (await self._session.execute(stmt)).one()
        return int(total or 0), int(correct or 0)

    async def subjective_average(self, student_id: str) -> Decimal | None:
        stmt = (
            select(func.avg(PracticeAnswer.score))
            .join(
                PracticeQuestion,
                PracticeQuestion.question_id == PracticeAnswer.question_id,
            )
            .where(
                PracticeAnswer.student_id == student_id,
                PracticeAnswer.grading_status == GRADED,
                PracticeQuestion.question_type.in_(SUBJECTIVE_TYPES),
                PracticeAnswer.score.is_not(None),
            )
        )
        value = (await self._session.execute(stmt)).scalar()
        if value is None:
            return None
        # SQLite 的 AVG 返回 float，PostgreSQL 返回 Decimal；统一成 Decimal 并量化到
        # 2 位小数（D08）：1.0714285714285714 → 1.07。
        return Decimal(str(value)).quantize(_SCORE_PRECISION, rounding=ROUND_HALF_UP)

    async def last_answer_at(self, student_id: str) -> datetime | None:
        """最近作答时间。

        「活跃」只看是否有作答动作，不要求已判分（需求 §8.4.2 原文为
        「最近作答时间」，不是「最近判分时间」）。
        """
        stmt = select(func.max(PracticeAnswer.answered_at)).where(
            PracticeAnswer.student_id == student_id,
        )
        return (await self._session.execute(stmt)).scalar()

    async def answers(
        self, student_id: str, since: date | None = None
    ) -> list[AnswerRow]:
        stmt = (
            select(
                PracticeQuestion.chapter_id,
                PracticeQuestion.question_type,
                PracticeSession.session_type,
                PracticeAnswer.is_correct,
                PracticeAnswer.score,
                PracticeAnswer.answered_at,
                PracticeQuestion.content,
                PracticeSession.course_id,
            )
            .join(
                PracticeQuestion,
                PracticeQuestion.question_id == PracticeAnswer.question_id,
            )
            .join(
                PracticeSession,
                PracticeSession.practice_id == PracticeAnswer.practice_id,
            )
            .where(
                PracticeAnswer.student_id == student_id,
                *valid_judgement(),
            )
            .order_by(PracticeAnswer.answered_at)
        )
        if since is not None:
            stmt = stmt.where(
                PracticeAnswer.answered_at >= beijing_day_start_utc(since)
            )

        rows = (await self._session.execute(stmt)).all()
        titles = await self._chapter_titles({row[7] for row in rows})
        return [
            AnswerRow(
                chapter_id=row[0],
                # 平台章节名；拿不到时保持 None，由接口层降级（绝不猜名字）。
                chapter_title=titles.get(str(row[0])) if row[0] is not None else None,
                question_type=row[1],
                session_type=row[2],
                is_correct=row[3],
                score=row[4],
                answered_at=row[5],
                stem=_stem_of(row[6]),
            )
            for row in rows
        ]

    async def _chapter_titles(self, course_ids: set) -> dict[str, str]:
        if self._chapter_catalog is None:
            return {}
        return await self._chapter_catalog.names(cid for cid in course_ids if cid)


def _stem_of(content: object) -> str | None:
    """从 practice_question.content 取题干。

    content 是 JSON 列，历史数据里结构不完全一致（`{"stem": ...}` /
    `{"question": ...}` / 纯字符串）。取不到或为空时返回 None，
    由调用方降级为「未提供题干」，不编造内容。
    """
    if isinstance(content, str):
        text = content.strip()
        return text[:120] or None
    if not isinstance(content, dict):
        return None
    for key in ("stem", "question", "title"):
        value = content.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()[:120]
    return None
