"""出题质量门禁编排：确定性校验 + 可选 LLM 语义评审。

本文件属于 exam_paper_generation 的 infrastructure 层，依赖本上下文 domain 的纯规则、
评审提示词与 shared 的真实模型入口；不暴露 REST、不读写数据库。

模式：
- off：只做确定性校验，不调评审模型；
- shadow：调评审、写日志，但不丢弃题目；
- enforce：确定性校验和评审不通过都丢弃，由适配器补题。

评审模型不可用或返回非法 JSON 时 fail-open：保留题目并写日志，避免评审服务故障
导致整套题无法生成。质量分只进结构化日志，不进入 API/数据库。
"""

import asyncio
import logging
import os
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from contexts.exam_paper_generation.domain.quality import (
    QualityDrop,
    check_deterministic_quality,
    verify_evidence,
)
from contexts.exam_paper_generation.domain.quality_review import (
    QUALITY_REVIEW_TEMPERATURE,
    QualityReview,
    build_quality_review_messages,
    parse_quality_reviews,
    review_failures,
    summarize_scores,
)
from shared.infrastructure.llm import ainvoke_llm

logger = logging.getLogger(__name__)

# 模块私有环境变量：只控制语义评审，确定性校验始终开启。
QUALITY_REVIEW_MODE_ENV = "EXAM_QUALITY_REVIEW_MODE"
# 合法模式。
VALID_QUALITY_MODES = ("off", "shadow", "enforce")
# 默认关闭，避免合并后未经校准就改变生产行为。
DEFAULT_QUALITY_MODE = "off"
# 评审模型并发上限，使用独立信号量，避免与生成批次互相等待。
QUALITY_REVIEW_CONCURRENCY = 3
# 评审失败最多重试次数；仍失败则 fail-open。
MAX_REVIEW_RETRIES = 1
# 单个被引用素材片段进入评审提示词的最大字符数。
MAX_REVIEW_SOURCE_CHARS = 4000
# source_index 无效时，回退使用全部素材的最大字符数。
MAX_FALLBACK_SOURCE_CHARS = 8000

# 评审函数签名：接收 messages 与 temperature，返回模型文本。
Reviewer = Callable[..., Awaitable[str]]


@dataclass
class QualityBatchResult:
    """一批题目的质量门禁结果。

    参数:
        kept: 可以进入后续补题/落库的题目，仍含内部素材下标。
        dropped: 本轮确定丢弃的题目及原因。
        flagged: shadow 模式下发现但未丢弃的质量问题。
        reviewed: 实际拿到评审结果的题目数。
        unreviewed: 没有评审结果、按 fail-open 保留的题目数。
        review_calls: 本轮评审模型调用次数。
        scores: 评审各维度平均分，供日志使用。
        latency_ms: 本轮质量门禁耗时，单位毫秒。
    """

    kept: list[dict[str, Any]]
    dropped: list[QualityDrop]
    flagged: list[QualityDrop]
    reviewed: int
    unreviewed: int
    review_calls: int
    scores: dict[str, float]
    latency_ms: int


class QualityGate:
    """按批执行质量校验；每个出题适配器持有一个实例。"""

    def __init__(
        self,
        *,
        mode: str = DEFAULT_QUALITY_MODE,
        reviewer: Reviewer | None = None,
        review_concurrency: int = QUALITY_REVIEW_CONCURRENCY,
    ):
        """保存门禁模式、评审函数和并发限制。

        参数:
            mode: off/shadow/enforce。
            reviewer: 异步评审函数；None 时使用共享 ainvoke_llm。
            review_concurrency: 评审并发上限，必须大于 0。

        异常:
            ValueError: 模式非法或并发上限非正。
        """
        normalized = str(mode).strip().lower()
        if normalized not in VALID_QUALITY_MODES:
            raise ValueError(
                f"{QUALITY_REVIEW_MODE_ENV} 必须是 off/shadow/enforce"
            )
        if review_concurrency <= 0:
            raise ValueError("评审并发上限必须大于 0")
        self.mode = normalized
        self.reviewer = reviewer or ainvoke_llm
        self._semaphore = asyncio.Semaphore(review_concurrency)

    @classmethod
    def from_env(cls, reviewer: Reviewer | None = None) -> "QualityGate":
        """从模块私有环境变量构造门禁。

        参数:
            reviewer: 可选评审函数，测试可注入；None 时使用真实模型入口。

        返回:
            QualityGate: 读取环境后的门禁实例。

        异常:
            ValueError: 环境变量不是 off/shadow/enforce。
        """
        raw = os.environ.get(QUALITY_REVIEW_MODE_ENV, DEFAULT_QUALITY_MODE)
        return cls(mode=raw, reviewer=reviewer)

    async def apply(
        self,
        *,
        question_type: str,
        questions: list[dict[str, Any]],
        items: list[dict[str, Any]],
        session_mode: str,
        course_id: str | None = None,
        chapter_id: str | None = None,
        batch_index: int = 0,
    ) -> QualityBatchResult:
        """对一批题目执行质量校验。

        参数:
            question_type: 本批题型。
            questions: 规范化题目，含 _source_index 内部字段。
            items: 已清洗素材列表。
            session_mode: practice 或 chapter_exam，决定使用正文还是摘要。
            course_id: 课程 ID，仅用于日志。
            chapter_id: 章节 ID，仅用于日志。
            batch_index: 批次序号，仅用于日志。

        返回:
            QualityBatchResult: 保留、丢弃、标记及评审统计。

        异常:
            Exception: 不主动抛业务异常；评审异常内部转 fail-open。
        """
        started = time.perf_counter()
        kept: list[dict[str, Any]] = []
        dropped: list[QualityDrop] = []
        flagged: list[QualityDrop] = []

        for question in questions:
            content = question.get("content")
            reference = question.get("reference_answer")
            reasons = check_deterministic_quality(
                question_type,
                content,
                reference,
                question.get("explanation"),
            )
            if reasons:
                drop = QualityDrop(question=question, reasons=tuple(reasons))
                dropped.append(drop)
                self._log_issue(
                    "dropped",
                    drop,
                    question_type,
                    course_id,
                    chapter_id,
                    batch_index,
                    None,
                )
                continue
            if question.get("_source_index_valid") is not True:
                if self.mode == "enforce":
                    drop = QualityDrop(question=question, reasons=("source_unverified",))
                    dropped.append(drop)
                    self._log_issue(
                        "dropped",
                        drop,
                        question_type,
                        course_id,
                        chapter_id,
                        batch_index,
                        None,
                    )
                    continue
                issue = QualityDrop(
                    question=question, reasons=("source_unverified",)
                )
                flagged.append(issue)
                self._log_issue(
                    "flagged",
                    issue,
                    question_type,
                    course_id,
                    chapter_id,
                    batch_index,
                    None,
                )
            kept.append(question)

        if not kept or self.mode == "off":
            self._log_summary(
                question_type,
                batch_index,
                course_id,
                chapter_id,
                len(questions),
                kept,
                dropped,
                flagged,
                0,
                len(kept),
                0,
                {},
                started,
            )
            return QualityBatchResult(
                kept=kept,
                dropped=dropped,
                flagged=flagged,
                reviewed=0,
                unreviewed=len(kept),
                review_calls=0,
                scores={},
                latency_ms=self._elapsed_ms(started),
            )

        sources = self._build_source_sections(kept, items, session_mode)
        reviews, review_calls = await self._review(
            question_type,
            kept,
            sources,
            course_id,
            chapter_id,
            batch_index,
        )
        if reviews is None:
            self._log_summary(
                question_type,
                batch_index,
                course_id,
                chapter_id,
                len(questions),
                kept,
                dropped,
                flagged,
                0,
                len(kept),
                review_calls,
                {},
                started,
            )
            return QualityBatchResult(
                kept=kept,
                dropped=dropped,
                flagged=flagged,
                reviewed=0,
                unreviewed=len(kept),
                review_calls=review_calls,
                scores={},
                latency_ms=self._elapsed_ms(started),
            )

        reviewed_questions: list[dict[str, Any]] = []
        unreviewed = 0
        for index, question in enumerate(kept):
            review = reviews.get(index)
            if review is None:
                unreviewed += 1
                reviewed_questions.append(question)
                continue
            reasons = list(review_failures(review, question_type))
            if not verify_evidence(
                list(review.evidence),
                self._source_text_for_question(question, items, session_mode),
            ):
                reasons.append("evidence_not_found")
            if not reasons:
                reviewed_questions.append(question)
                continue
            issue = QualityDrop(question=question, reasons=tuple(reasons))
            if self.mode == "enforce":
                dropped.append(issue)
                self._log_issue(
                    "dropped",
                    issue,
                    question_type,
                    course_id,
                    chapter_id,
                    batch_index,
                    review,
                )
            else:
                flagged.append(issue)
                self._log_issue(
                    "flagged",
                    issue,
                    question_type,
                    course_id,
                    chapter_id,
                    batch_index,
                    review,
                )
                reviewed_questions.append(question)

        scores = summarize_scores(list(reviews.values()))
        self._log_summary(
            question_type,
            batch_index,
            course_id,
            chapter_id,
            len(questions),
            reviewed_questions,
            dropped,
            flagged,
            len(reviews),
            unreviewed,
            review_calls,
            scores,
            started,
        )
        return QualityBatchResult(
            kept=reviewed_questions,
            dropped=dropped,
            flagged=flagged,
            reviewed=len(reviews),
            unreviewed=unreviewed,
            review_calls=review_calls,
            scores=scores,
            latency_ms=self._elapsed_ms(started),
        )

    async def _review(
        self,
        question_type: str,
        questions: list[dict[str, Any]],
        sources: list[dict[str, Any]],
        course_id: str | None,
        chapter_id: str | None,
        batch_index: int,
    ) -> tuple[dict[int, QualityReview] | None, int]:
        """调用评审模型并解析结果；失败重试一次。

        参数:
            question_type: 本批题型。
            questions: 待评审题目。
            sources: 素材片段。
            course_id: 课程 ID，仅日志。
            chapter_id: 章节 ID，仅日志。
            batch_index: 批次序号，仅日志。

        返回:
            tuple[dict[int, QualityReview] | None, int]: 按题目下标映射的评审结果与
            实际调用次数；失败时结果为 None。
        """
        messages = build_quality_review_messages(question_type, questions, sources)
        calls = 0
        for attempt in range(MAX_REVIEW_RETRIES + 1):
            calls += 1
            try:
                async with self._semaphore:
                    text = await self.reviewer(
                        messages, temperature=QUALITY_REVIEW_TEMPERATURE
                    )
                reviews = parse_quality_reviews(text, len(questions))
                if reviews is None:
                    raise ValueError("评审结果不是合法 JSON")
                return {review.index: review for review in reviews}, calls
            except Exception:
                logger.warning(
                    "practice_quality_review_failed",
                    extra={
                        "course_id": course_id,
                        "chapter_id": chapter_id,
                        "question_type": question_type,
                        "batch_index": batch_index,
                        "retry": attempt,
                    },
                )
        return None, calls

    def _build_source_sections(
        self,
        questions: list[dict[str, Any]],
        items: list[dict[str, Any]],
        session_mode: str,
    ) -> list[dict[str, Any]]:
        """按题目引用的素材下标构造评审素材片段。

        参数:
            questions: 本批题目。
            items: 已清洗素材。
            session_mode: practice/chapter_exam。

        返回:
            list[dict[str, Any]]: 每项含 index/title/text 的素材片段；
            有来源不明题目时追加 index=-1 的全量兜底片段。
        """
        sections: list[dict[str, Any]] = []
        seen: set[int] = set()
        needs_fallback = False
        for question in questions:
            index = question.get("_source_index")
            if (
                question.get("_source_index_valid") is True
                and isinstance(index, int)
                and not isinstance(index, bool)
                and 0 <= index < len(items)
            ):
                if index in seen:
                    continue
                seen.add(index)
                sections.append(
                    {
                        "index": index,
                        "title": str(items[index].get("title") or f"素材{index}"),
                        "text": self._item_text(items[index], session_mode)[
                            :MAX_REVIEW_SOURCE_CHARS
                        ],
                    }
                )
            else:
                needs_fallback = True
        if needs_fallback:
            sections.append(
                {
                    "index": -1,
                    "title": "全部素材（来源不明）",
                    "text": self._fallback_context(items, session_mode)[
                        :MAX_FALLBACK_SOURCE_CHARS
                    ],
                }
            )
        return sections

    def _source_text_for_question(
        self,
        question: dict[str, Any],
        items: list[dict[str, Any]],
        session_mode: str,
    ) -> str:
        """取一道题用于证据核验的素材文本。

        参数:
            question: 规范化题目。
            items: 已清洗素材。
            session_mode: practice/chapter_exam。

        返回:
            str: 引用素材正文；来源不明时返回全量兜底文本。
        """
        index = question.get("_source_index")
        if (
            question.get("_source_index_valid") is True
            and isinstance(index, int)
            and not isinstance(index, bool)
            and 0 <= index < len(items)
        ):
            return self._item_text(items[index], session_mode)[:MAX_REVIEW_SOURCE_CHARS]
        return self._fallback_context(items, session_mode)[:MAX_FALLBACK_SOURCE_CHARS]

    def _item_text(self, item: dict[str, Any], session_mode: str) -> str:
        """按模式取单条素材正文，口径与生成提示词一致。

        参数:
            item: 已清洗素材。
            session_mode: practice/chapter_exam。

        返回:
            str: 用于评审的素材文本。
        """
        if session_mode == "chapter_exam":
            return str(item.get("summary") or "") or str(item.get("content") or "")[:800]
        return str(item.get("content") or "") or str(item.get("summary") or "")

    def _fallback_context(self, items: list[dict[str, Any]], session_mode: str) -> str:
        """拼接来源不明题目的兜底素材上下文。

        参数:
            items: 已清洗素材。
            session_mode: practice/chapter_exam。

        返回:
            str: 带编号的素材文本，最多由调用方截断。
        """
        sections: list[str] = []
        for index, item in enumerate(items):
            title = str(item.get("title") or f"素材{index}")
            sections.append(
                f"【素材 {index}】{title}\n{self._item_text(item, session_mode)}"
            )
        return "\n\n".join(sections)

    def _log_issue(
        self,
        action: str,
        drop: QualityDrop,
        question_type: str,
        course_id: str | None,
        chapter_id: str | None,
        batch_index: int,
        review: QualityReview | None,
    ) -> None:
        """记录单题丢弃或标记日志。

        参数:
            action: dropped 或 flagged。
            drop: 题目与原因。
            question_type: 题型。
            course_id: 课程 ID。
            chapter_id: 章节 ID。
            batch_index: 批次序号。
            review: 语义评审结果，确定性失败时为 None。

        返回:
            无。

        副作用:
            写结构化日志；不记录完整参考答案或解析。
        """
        content = drop.question.get("content") or {}
        stem = str(content.get("stem") or "")
        extra: dict[str, Any] = {
            "action": action,
            "mode": self.mode,
            "course_id": course_id,
            "chapter_id": chapter_id,
            "question_type": question_type,
            "batch_index": batch_index,
            "source_index": drop.question.get("_source_index"),
            "video_id": drop.question.get("video_id"),
            "reasons": list(drop.reasons),
            "stem_preview": " ".join(stem.split())[:80],
        }
        if review is not None:
            extra["scores"] = {
                "faithfulness": review.faithfulness,
                "answerability": review.answerability,
                "answer_correctness": review.answer_correctness,
                "clarity": review.clarity,
                "distractor_quality": review.distractor_quality,
            }
            extra["review_reason"] = review.reason
        if action == "dropped":
            logger.warning("practice_quality_question_dropped", extra=extra)
        else:
            logger.info("practice_quality_question_flagged", extra=extra)

    def _log_summary(
        self,
        question_type: str,
        batch_index: int,
        course_id: str | None,
        chapter_id: str | None,
        requested: int,
        kept: list[dict[str, Any]],
        dropped: list[QualityDrop],
        flagged: list[QualityDrop],
        reviewed: int,
        unreviewed: int,
        review_calls: int,
        scores: dict[str, float],
        started: float,
    ) -> None:
        """记录一批题目的质量门禁汇总日志。

        参数:
            question_type: 题型。
            batch_index: 批次序号。
            course_id: 课程 ID。
            chapter_id: 章节 ID。
            requested: 本批入参题量。
            kept: 最终保留题。
            dropped: 丢弃题。
            flagged: 标记题。
            reviewed: 已评审题数。
            unreviewed: 未评审题数。
            review_calls: 评审调用次数。
            scores: 平均分。
            started: perf_counter 起点。

        返回:
            无。

        副作用:
            写结构化日志。
        """
        logger.info(
            "practice_quality_review",
            extra={
                "mode": self.mode,
                "course_id": course_id,
                "chapter_id": chapter_id,
                "question_type": question_type,
                "batch_index": batch_index,
                "requested": requested,
                "kept": len(kept),
                "dropped": len(dropped),
                "flagged": len(flagged),
                "reviewed": reviewed,
                "unreviewed": unreviewed,
                "review_calls": review_calls,
                "scores": scores,
                "latency_ms": self._elapsed_ms(started),
            },
        )

    def _elapsed_ms(self, started: float) -> int:
        """计算从 started 到当前的毫秒数。

        参数:
            started: time.perf_counter() 的起点。

        返回:
            int: 非负毫秒数。
        """
        return max(0, int((time.perf_counter() - started) * 1000))
