"""归因证据构建。

LLM 只能看到这里算好的事实，不允许自行推断——这是「核心统计用确定性代码」
（§8.4）的落地方式。
"""

from __future__ import annotations

from ..model.accuracy import Accuracy
from ..model.attribution import ChapterEvidence
from ..model.rows import ChapterSessionStat, ChapterTypeStat
from .answer_aggregator import group_by_chapter_any
from .weakness_detector import ChapterAccuracy

#: 归因证据里展示的题型（固定四种，与 v0.5 冻结枚举一致）
QUESTION_TYPE_LABELS = {
    "indefinite": "不定项选择",
    "code": "代码填空",
    "essay": "论述题",
    "scenario": "场景分析题",
}

SESSION_TYPE_LABELS = {
    "practice": "练习",
    "chapter_exam": "考试",
}


def build_evidence(
    chapter: ChapterAccuracy,
    type_stats: list[ChapterTypeStat],
    session_stats: list[ChapterSessionStat],
    wrong_stems: tuple[str, ...] | list[str] = (),
) -> ChapterEvidence:
    """为单个章节组装证据。

    只统计该章节自己的数据；没有数据的题型/会话类型不会出现在证据里。
    wrong_stems 是该章节的错题题干（D06），最多保留 5 条。
    """
    by_type: dict[str, Accuracy] = {}
    for stat in type_stats:
        if stat.chapter_id != chapter.chapter_id:
            continue
        by_type[stat.question_type] = Accuracy.of(stat.correct, stat.total)

    by_session: dict[str, Accuracy] = {}
    for stat in session_stats:
        if stat.chapter_id != chapter.chapter_id:
            continue
        by_session[stat.session_type] = Accuracy.of(stat.correct, stat.total)

    return ChapterEvidence(
        chapter_id=chapter.chapter_id,
        chapter_title=chapter.chapter_title,
        accuracy=chapter.accuracy,
        by_question_type=by_type,
        by_session_type=by_session,
        wrong_stems=tuple(stem for stem in wrong_stems if stem)[:5],
    )


def describe_evidence(evidence: ChapterEvidence) -> str:
    """把证据渲染成给 LLM 的结构化文本（便于测试与排查）。"""
    lines = [
        f"章节：{evidence.display_title}",
        f"整体正确率：{evidence.accuracy.to_text()}",
    ]
    if evidence.by_question_type:
        parts = [
            f"{QUESTION_TYPE_LABELS.get(k, k)} {v.to_text()}"
            for k, v in sorted(evidence.by_question_type.items())
        ]
        lines.append("分题型：" + "，".join(parts))
    if evidence.by_session_type:
        parts = [
            f"{SESSION_TYPE_LABELS.get(k, k)} {v.to_text()}"
            for k, v in sorted(evidence.by_session_type.items())
        ]
        lines.append("分来源：" + "，".join(parts))
    if evidence.wrong_stems:
        lines.append("错题（最近，最多 5 条）：")
        lines.extend(
            f"{index}. {stem}"
            for index, stem in enumerate(evidence.wrong_stems, start=1)
        )
    return "\n".join(lines)


__all__ = [
    "build_evidence",
    "describe_evidence",
    "QUESTION_TYPE_LABELS",
    "SESSION_TYPE_LABELS",
    "group_by_chapter_any",
]
