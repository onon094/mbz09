"""FR-024 薄弱点归因用例。

编排流程：
1. 取全部已判分作答（章节维度需要历史累积，不设窗口）
2. 按「章节 × 会话类型」加权求正确率
3. 严格 <60% 升序取前 3
4. 逐条构建证据 → 调 LLM → 失败或非法输出则降级为确定性兜底
"""

from __future__ import annotations

import logging

from ..application.config import DEFAULT_CONFIG, AnalyticsConfig
from ..domain.model.attribution import AttributionResult
from ..domain.model.weakness import Weakness, WeaknessReport
from ..domain.port.attribution_port import AttributionPort
from ..domain.port.repositories import AnalyticsQueryRepository
from ..domain.service.answer_aggregator import session_stats, type_stats
from ..domain.service.evidence_builder import build_evidence
from ..domain.service.fallback_attribution import FallbackAttribution
from ..domain.service.scoring import ScoringConfig
from ..domain.service.weakness_detector import (
    ChapterAccuracy,
    compute_chapter_accuracy,
    detect_weaknesses,
)

logger = logging.getLogger(__name__)


def _wrong_stems_by_chapter(answers) -> dict[str, list[str]]:
    """按章节收集错题题干（最多 5 条/章节），供归因证据使用。

    只取「已判分且判为错误」且有题干的作答；答对的不进证据。
    """
    grouped: dict[str, list[str]] = {}
    for answer in answers:
        if answer.is_correct is not False:
            continue
        if not answer.chapter_id or not answer.stem:
            continue
        bucket = grouped.setdefault(answer.chapter_id, [])
        if len(bucket) < 5 and answer.stem not in bucket:
            bucket.append(answer.stem)
    return grouped


class GetWeaknesses:
    """识别薄弱章节并给出归因与行动建议。"""

    def __init__(
        self,
        repository: AnalyticsQueryRepository,
        attribution: AttributionPort,
        config: AnalyticsConfig = DEFAULT_CONFIG,
    ) -> None:
        self._repository = repository
        self._attribution = attribution
        self._config = config
        self._fallback = FallbackAttribution()
        self._scoring = ScoringConfig(
            practice_weight=config.practice_weight,
            exam_weight=config.exam_weight,
            min_exam_sample=config.min_exam_sample,
        )

    async def execute(self, student_id: str) -> WeaknessReport:
        answers = list(await self._repository.answers(student_id, since=None))
        chapters = compute_chapter_accuracy(session_stats(answers), self._scoring)
        weak = detect_weaknesses(
            chapters,
            threshold=self._config.weakness_threshold,
            limit=self._config.weakness_limit,
        )

        by_type = type_stats(answers)
        by_session = session_stats(answers)
        wrong_stems = _wrong_stems_by_chapter(answers)
        items = [
            await self._build_item(chapter, by_type, by_session, wrong_stems)
            for chapter in weak
        ]
        return WeaknessReport(student_id=student_id, items=tuple(items))

    async def _build_item(
        self, chapter: ChapterAccuracy, by_type, by_session, wrong_stems=None
    ) -> Weakness:
        stems = (wrong_stems or {}).get(chapter.chapter_id, ())
        evidence = build_evidence(chapter, by_type, by_session, wrong_stems=stems)
        result, source = await self._attribute(evidence)
        return Weakness(
            chapter_id=chapter.chapter_id,
            chapter_title=chapter.chapter_title,
            accuracy=chapter.accuracy,
            reason=result.reason,
            actions=result.actions,
            source=source,  # type: ignore[arg-type]
            wrong_questions=evidence.wrong_stems,
        )

    async def _attribute(self, evidence) -> tuple[AttributionResult, str]:
        """调 LLM；任何失败（超时、非法 JSON、非法行动类型）都降级。"""
        try:
            result = await self._attribution.explain(evidence)
            return result, "llm"
        except Exception as exc:  # noqa: BLE001 - 归因失败不能影响整页
            logger.warning(
                "analytics_attribution_fallback",
                extra={"chapter_id": evidence.chapter_id, "error": str(exc)},
            )
            fallback = self._fallback.build(
                evidence, max_actions=self._config.max_actions_per_weakness
            )
            return fallback, "fallback"
