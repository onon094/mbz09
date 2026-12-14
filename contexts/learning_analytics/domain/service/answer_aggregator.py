"""把原始作答聚合成分组统计。

为什么在 Python 里做日期切分：`DATE()` 的时区行为在 SQLite 与 PostgreSQL
上不一致（PostgreSQL 需要 INTERVAL、SQLite 需要修饰符）。单学生 90 天内的
作答量很小，取回后在领域层按固定 +8 切日，既跨库可移植，又能被单测覆盖。

北京时区无夏令时，固定 UTC+8 即可。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from ..model.accuracy import Accuracy
from ..model.profile import ChapterMastery
from ..model.rows import (
    AnswerRow,
    ChapterDailyRow,
    ChapterSessionStat,
    ChapterTypeStat,
)

BEIJING_OFFSET = timezone(timedelta(hours=8))


def local_date(moment: datetime, tz=BEIJING_OFFSET) -> date:
    """把 UTC 时间转成北京时间的日期。

    naive datetime 视为 UTC（表字段为 UTCDateTime）。
    """
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(tz).date()


def has_chapter(answer: AnswerRow) -> bool:
    return bool(answer.chapter_id)


def bucket_by_local_date(
    answers: list[AnswerRow], tz=BEIJING_OFFSET
) -> list[ChapterDailyRow]:
    """按「章节 × 北京日期」汇总；无章节归属的作答被跳过（§8.4.3）。"""
    buckets: dict[tuple[str, date], list[int]] = {}
    titles: dict[str, str | None] = {}
    for answer in answers:
        if not has_chapter(answer):
            continue
        day = local_date(answer.answered_at, tz)
        key = (answer.chapter_id, day)  # type: ignore[arg-type]
        stat = buckets.setdefault(key, [0, 0])
        stat[0] += 1
        if answer.is_correct:
            stat[1] += 1
        titles.setdefault(key[0], answer.chapter_title)

    rows = [
        ChapterDailyRow(
            chapter_id=chapter_id,
            chapter_title=titles.get(chapter_id),
            stat_date=day,
            total=total,
            correct=correct,
        )
        for (chapter_id, day), (total, correct) in buckets.items()
    ]
    rows.sort(key=lambda r: (r.stat_date, r.chapter_id))
    return rows


def session_stats(answers: list[AnswerRow]) -> list[ChapterSessionStat]:
    """按「章节 × 会话类型」汇总，供加权使用。"""
    buckets: dict[tuple[str, str], list[int]] = {}
    titles: dict[str, str | None] = {}
    for answer in answers:
        if not has_chapter(answer):
            continue
        key = (answer.chapter_id, answer.session_type)  # type: ignore[arg-type]
        stat = buckets.setdefault(key, [0, 0])
        stat[0] += 1
        if answer.is_correct:
            stat[1] += 1
        titles.setdefault(key[0], answer.chapter_title)

    return [
        ChapterSessionStat(
            chapter_id=chapter_id,
            chapter_title=titles.get(chapter_id),
            session_type=session_type,
            total=total,
            correct=correct,
        )
        for (chapter_id, session_type), (total, correct) in buckets.items()
    ]


def type_stats(answers: list[AnswerRow]) -> list[ChapterTypeStat]:
    """按「章节 × 题型」汇总，供归因证据使用。"""
    buckets: dict[tuple[str, str], list[int]] = {}
    titles: dict[str, str | None] = {}
    for answer in answers:
        if not has_chapter(answer):
            continue
        key = (answer.chapter_id, answer.question_type)  # type: ignore[arg-type]
        stat = buckets.setdefault(key, [0, 0])
        stat[0] += 1
        if answer.is_correct:
            stat[1] += 1
        titles.setdefault(key[0], answer.chapter_title)

    return [
        ChapterTypeStat(
            chapter_id=chapter_id,
            chapter_title=titles.get(chapter_id),
            question_type=question_type,
            total=total,
            correct=correct,
        )
        for (chapter_id, question_type), (total, correct) in buckets.items()
    ]


def chapter_overview(answers: list[AnswerRow]) -> list[ChapterMastery]:
    """按章节汇总作答量与正确率（分章节展示用）。

    与趋势/薄弱点同口径：只算有章节归属的作答；排序按作答量倒序，
    题多的章节排前面，便于老师先看主战场。
    """
    buckets: dict[str, list[int]] = {}
    titles: dict[str, str | None] = {}
    for answer in answers:
        if not has_chapter(answer):
            continue
        stat = buckets.setdefault(answer.chapter_id, [0, 0])  # type: ignore[arg-type]
        stat[0] += 1
        if answer.is_correct:
            stat[1] += 1
        titles.setdefault(answer.chapter_id, answer.chapter_title)  # type: ignore[arg-type]

    items = [
        ChapterMastery(
            chapter_id=chapter_id,
            chapter_title=titles.get(chapter_id),
            judged_total=total,
            judged_correct=correct,
            accuracy=Accuracy.of(correct, total),
        )
        for chapter_id, (total, correct) in buckets.items()
    ]
    items.sort(key=lambda item: (-item.judged_total, item.chapter_id))
    return items


def group_by_chapter_any(rows) -> dict[str, list]:
    """通用按章节分组（保持插入顺序）。"""
    grouped: defaultdict[str, list] = defaultdict(list)
    for row in rows:
        grouped[row.chapter_id].append(row)
    return dict(grouped)
