"""self_practice 领域业务规则。

本文件属于 domain 层，负责：北京时间自然日与限额口径、素材条数与截断、上下文合并、
作答形状归一化、主观题及格判定、分值汇总与题目结构校验。所有函数为纯函数，不访问
数据库、不调用模型、不依赖框架，便于单元测试。
"""

from collections.abc import Iterable
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

from contexts.self_practice.domain.types import (
    ContentItem,
    QuestionType,
    SessionType,
)
from shared.common.exception.errors import ValidationError
from shared.common.util.data import natural_day_bounds, utc_now

# 每日限额（设计说明书 §7.3.1 / FR-040），练习 2 次、考试 1 次。
DAILY_PRACTICE_LIMIT = 2
DAILY_EXAM_LIMIT = 1
# 素材上下文总长上限（§7.3.2）。
MAX_CONTEXT_CHARS = 30000
# 练习单条正文与考试单条摘要上限（§7.3.2）。
PRACTICE_ITEM_MAX_CHARS = 8000
EXAM_SUMMARY_MAX_CHARS = 800
# 练习素材条数兜底：至少 1 条，最多 100 条；实际选择由累计时长 45–120 分钟约束。
PRACTICE_MIN_ITEMS = 1
PRACTICE_MAX_ITEMS = 100
# 主观题及格线比例（§7.3.5 / 附录 A.3）。
SUBJECTIVE_PASS_RATIO = 0.6
# 题型允许的选项数（§6.2 / §8.5）。
INDEFINITE_OPTION_COUNT = 4
# 论述/场景参考要点的数量区间（§8.5 L2）。
KEY_POINT_MIN = 3
KEY_POINT_MAX = 5


def quota_limit(session_type: SessionType) -> int:
    """返回某会话类型的每日限额。

    参数:
        session_type: practice 或 chapter_exam。

    返回:
        int: 练习 2，考试 1。

    异常:
        ValueError: 会话类型不在冻结枚举内。
    """
    if session_type == "practice":
        return DAILY_PRACTICE_LIMIT
    if session_type == "chapter_exam":
        return DAILY_EXAM_LIMIT
    raise ValueError(f"未知会话类型：{session_type}")


def shanghai_today(now: datetime | None = None, zone: str = "Asia/Shanghai") -> date:
    """把当前 UTC 时间换算成北京时间日期，作为限额自然日。

    参数:
        now: 带时区的当前时间；None 时取 utc_now()，测试可注入固定时间。
        zone: IANA 时区名，默认 Asia/Shanghai。

    返回:
        date: 该时区下的自然日。

    异常:
        ValueError: now 不是 timezone-aware。
    """
    current = now or utc_now()
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now 必须是 timezone-aware datetime")
    return current.astimezone(ZoneInfo(zone)).date()


def quota_window(now: datetime | None = None, zone: str = "Asia/Shanghai") -> tuple[datetime, datetime]:
    """返回限额自然日在 UTC 下的起止时间（左闭右开）。

    参数:
        now: 带时区的当前时间；None 时取 utc_now()。
        zone: IANA 时区名，默认 Asia/Shanghai。

    返回:
        tuple[datetime, datetime]: 自然日 UTC 起点（含）与终点（不含）。

    异常:
        ValueError: now 不是 timezone-aware。
    """
    day = shanghai_today(now, zone)
    return natural_day_bounds(day, zone)


def validate_item_count(session_type: SessionType, item_count: int) -> None:
    """校验请求携带的素材条数。

    参数:
        session_type: practice 或 chapter_exam。
        item_count: 请求 videos[] 的条数，练习至少 1 条、最多 100 条，考试至少 1 条。

    返回:
        无。

    异常:
        ValidationError: 条数不在允许区间，HTTP 422。
    """
    if session_type == "practice" and not (PRACTICE_MIN_ITEMS <= item_count <= PRACTICE_MAX_ITEMS):
        raise ValidationError(
            f"练习需要 {PRACTICE_MIN_ITEMS}–{PRACTICE_MAX_ITEMS} 条视频素材",
            details={"field": "videos", "count": item_count},
        )
    if session_type == "chapter_exam" and item_count < 1:
        raise ValidationError(
            "考试至少需要 1 条视频素材",
            details={"field": "videos", "count": item_count},
        )


def compact_text(value: str | None) -> str:
    """压缩首尾空白与连续空行，不改变正文语义。

    参数:
        value: 原始文本，可为 None。

    返回:
        str: 去掉行尾空白、连续空行最多保留两个的文本；None 视为空字符串。
    """
    if not value:
        return ""
    lines = [line.rstrip() for line in value.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    compacted: list[str] = []
    blank_count = 0  # 连续空行计数，最多保留 2 个
    for line in lines:
        if line.strip():
            blank_count = 0
            compacted.append(line)
            continue
        blank_count += 1
        if blank_count <= 2:
            compacted.append("")
    return "\n".join(compacted).strip()


def context_text(item: ContentItem, session_type: SessionType) -> str:
    """返回参与合并上下文的正文：练习取 content，考试取 summary。

    参数:
        item: 素材条目。
        session_type: practice 或 chapter_exam。

    返回:
        str: 已压缩的正文文本，可能为空字符串。
    """
    if session_type == "practice":
        return compact_text(item.content or item.summary)
    return compact_text(item.summary or item.content[:EXAM_SUMMARY_MAX_CHARS])


def merge_context(items: Iterable[ContentItem], session_type: SessionType) -> str:
    """把多条素材合并成带标题分节的上下文。

    参数:
        items: 素材条目列表，顺序即分节顺序。
        session_type: practice 按「标题 + 正文」；chapter_exam 按「标题 + 摘要」。

    返回:
        str: 形如 ``## 标题\\n正文`` 的分节文本，节间空一行。
    """
    sections: list[str] = []
    for item in items:
        title = compact_text(item.title) or item.video_id
        body = context_text(item, session_type)
        sections.append(f"## {title}\n{body}")
    return "\n\n".join(sections)


def prepare_items(
    items: list[ContentItem],
    session_type: SessionType,
    *,
    max_context_chars: int = MAX_CONTEXT_CHARS,
    practice_item_max_chars: int = PRACTICE_ITEM_MAX_CHARS,
    exam_summary_max_chars: int = EXAM_SUMMARY_MAX_CHARS,
) -> tuple[list[ContentItem], list[str]]:
    """清洗、截断并剔除空素材，返回可提交给出题生产者的条目。

    处理顺序：校验条数 → 逐条压缩 → 练习正文/考试摘要截断 → 剔除无内容条目 →
    上下文总量截断。任一环节的变化写入 warnings，不静默丢失。

    参数:
        items: 请求或素材源提供的条目，顺序保留。
        session_type: practice 或 chapter_exam。
        max_context_chars: 合并上下文总长上限。
        practice_item_max_chars: 练习单条正文上限。
        exam_summary_max_chars: 考试单条摘要上限。

    返回:
        tuple[list[ContentItem], list[str]]: 处理后的条目与告警文本列表。

    异常:
        ValidationError: 条数非法；剔除空内容后练习不足 1 条或考试为 0 条。
    """
    validate_item_count(session_type, len(items))
    warnings: list[str] = []
    prepared: list[ContentItem] = []
    for item in items:
        video_id = (item.video_id or "").strip()
        if not video_id:
            raise ValidationError("video_id 不能为空", details={"field": "videos.video_id"})
        content = compact_text(item.content)
        summary = compact_text(item.summary)
        if session_type == "practice":
            body = content or summary
            if not body:
                warnings.append(f"item_skipped: {video_id}")
                continue
            if len(body) > practice_item_max_chars:
                body = body[:practice_item_max_chars]
                warnings.append(f"item_truncated: {video_id}")
            prepared.append(replace(item, video_id=video_id, content=body))
            continue
        short_summary = summary or content[:exam_summary_max_chars]
        if not short_summary:
            warnings.append(f"item_skipped: {video_id}")
            continue
        if len(short_summary) > exam_summary_max_chars:
            short_summary = short_summary[:exam_summary_max_chars]
            warnings.append(f"item_truncated: {video_id}")
        prepared.append(replace(item, video_id=video_id, summary=short_summary))

    if session_type == "practice" and len(prepared) < PRACTICE_MIN_ITEMS:
        raise ValidationError(
            "有效素材不足，练习至少需要 1 条有内容的视频",
            details={"valid_count": len(prepared)},
        )
    if session_type == "chapter_exam" and not prepared:
        raise ValidationError("没有可用于出题的课程内容", details={"valid_count": 0})

    prepared, truncation_warnings = _cap_context(prepared, session_type, max_context_chars)
    warnings.extend(truncation_warnings)
    if session_type == "practice" and len(prepared) < PRACTICE_MIN_ITEMS:
        raise ValidationError(
            "上下文截断后有效素材不足 1 条",
            details={"valid_count": len(prepared)},
        )
    if not prepared:
        raise ValidationError("上下文截断后没有可用素材", details={"valid_count": 0})
    return prepared, warnings


def _cap_context(
    items: list[ContentItem], session_type: SessionType, max_chars: int
) -> tuple[list[ContentItem], list[str]]:
    """按顺序截断正文，使合并上下文总长不超过上限。

    参数:
        items: 已清洗的素材条目。
        session_type: practice 或 chapter_exam。
        max_chars: 总字符数上限。

    返回:
        tuple[list[ContentItem], list[str]]: 截断后的条目与告警。
    """
    if len(merge_context(items, session_type)) <= max_chars:
        return items, []
    # 标题与分节空行的固定开销先扣除，剩余预算才分配给正文，保证合并后总长不超限。
    full_context = merge_context(items, session_type)
    body_total = sum(len(context_text(item, session_type)) for item in items)
    overhead = max(0, len(full_context) - body_total)
    remaining = max(0, max_chars - overhead)  # 剩余可分配的正文预算
    capped: list[ContentItem] = []
    for item in items:
        body = context_text(item, session_type)
        if remaining <= 0:
            break
        allowed = min(len(body), remaining)
        remaining -= allowed
        trimmed = body[:allowed]
        if not trimmed:
            continue
        if session_type == "practice":
            capped.append(replace(item, content=trimmed))
        else:
            capped.append(replace(item, summary=trimmed))
    return capped, ["context_truncated"]


def normalize_answer_content(question_type: QuestionType, raw: Any) -> Any:
    """把前端提交的作答归一化为落库 JSON 结构。

    参数:
        question_type: 题目题型。
        raw: 原始作答；不定项为下标数组，代码为字符串数组，论述/场景为字符串。

    返回:
        Any: 不定项为去重升序 int 列表；代码为逐项 strip 后的字符串列表；
        论述/场景为原字符串。

    异常:
        ValidationError: 作答形状不符，整单拒绝，避免半套判分（HTTP 422）。
    """
    if question_type == "indefinite":
        if not isinstance(raw, list) or any(
            isinstance(value, bool) or not isinstance(value, int) for value in raw
        ):
            raise _shape_error(question_type, "应为选项下标数组")
        invalid = [value for value in raw if value < 0 or value >= INDEFINITE_OPTION_COUNT]
        if invalid:
            raise _shape_error(question_type, "选项下标必须在 0–3 之间")
        return sorted(set(raw))
    if question_type == "code":
        if not isinstance(raw, list) or any(not isinstance(value, str) for value in raw):
            raise _shape_error(question_type, "应为字符串数组")
        return [value.strip() for value in raw]
    if not isinstance(raw, str):
        raise _shape_error(question_type, "应为字符串")
    return raw


def empty_answer_content(question_type: QuestionType) -> Any:
    """返回某题型的空作答结构，用于缺答时补 0 分记录。

    参数:
        question_type: 题目题型。

    返回:
        Any: 不定项/代码为 []，论述/场景为 ""。
    """
    return [] if question_type in {"indefinite", "code"} else ""


def is_empty_answer(question_type: QuestionType, answer_content: Any) -> bool:
    """判断作答是否为空（空数组/全空白字符串数组/空串）。

    参数:
        question_type: 题目题型。
        answer_content: 已归一化的作答。

    返回:
        bool: 空作答为 True；空作答不调用模型，直接 0 分。
    """
    if question_type in {"indefinite", "code"}:
        if not isinstance(answer_content, list) or not answer_content:
            return True
        if question_type == "code":
            return all(not str(value).strip() for value in answer_content)
        return False
    return not str(answer_content or "").strip()


def subjective_is_correct(score: Decimal | None, full_score: Decimal, pass_ratio: float = SUBJECTIVE_PASS_RATIO) -> bool | None:
    """按「得分 ≥ 0.6 × 满分」判定主观题是否正确。

    参数:
        score: 模型给出的得分；None（待人工复核）时返回 None。
        full_score: 单题满分，必须大于 0。
        pass_ratio: 及格比例，默认 0.6。

    返回:
        bool | None: None 表示尚未评分，不能当作错误答案；否则为是否及格。
    """
    if score is None:
        return None
    return score >= full_score * Decimal(str(pass_ratio))


def to_decimal(value: Any) -> Decimal:
    """把 float/int/str 转为两位小数的 Decimal，兼容 DECIMAL(8,2)。

    参数:
        value: 数值或数值字符串，必须有限。

    返回:
        Decimal: 量化到小数点后两位的数值。

    异常:
        ValueError: 无法转换或不是有限数值。
    """
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"无法转换为金额：{value!r}") from exc
    if not result.is_finite():
        raise ValueError("金额必须是有限数值")
    return result.quantize(Decimal("0.01"))


def sum_scores(scores: Iterable[Decimal | None]) -> Decimal | None:
    """汇总非空得分；全部为 None 时返回 None。

    参数:
        scores: 各题得分，manual_review 的 None 不参与求和。

    返回:
        Decimal | None: 两位小数总分；没有已判分题目时为 None。
    """
    values = [score for score in scores if score is not None]
    if not values:
        return None
    return sum(values, Decimal("0.00")).quantize(Decimal("0.01"))


def validate_generated_question(
    question_type: QuestionType,
    content: dict[str, Any],
    reference_answer: dict[str, Any],
) -> bool:
    """对出题结果做 L1 结构校验（与生产者同一口径，编排者再兜底一次）。

    参数:
        question_type: 题目题型。
        content: 题干/选项/代码等 JSON 结构。
        reference_answer: 正确答案/参考要点 JSON 结构。

    返回:
        bool: 结构合法返回 True；任何字段不符合 §10.2 返回 False。
    """
    if not isinstance(content, dict) or not isinstance(reference_answer, dict):
        return False
    stem = content.get("stem")
    if not isinstance(stem, str) or not stem.strip():
        return False
    if question_type == "indefinite":
        options = content.get("options")
        if not isinstance(options, list) or len(options) != INDEFINITE_OPTION_COUNT:
            return False
        if any(not isinstance(option, str) or not option.strip() for option in options):
            return False
        correct_options = reference_answer.get("correct_options")
        if not isinstance(correct_options, list) or not correct_options:
            return False
        if any(
            isinstance(value, bool) or not isinstance(value, int) or value < 0 or value >= INDEFINITE_OPTION_COUNT
            for value in correct_options
        ):
            return False
        return len(correct_options) == len(set(correct_options))
    if question_type == "code":
        code = content.get("code")
        blanks = content.get("blanks")
        answers = reference_answer.get("blanks")
        if not isinstance(code, str) or not code.strip():
            return False
        if isinstance(blanks, bool) or not isinstance(blanks, int) or blanks < 1:
            return False
        return isinstance(answers, list) and len(answers) == blanks and all(
            isinstance(answer, str) and answer.strip() for answer in answers
        )
    scenario = content.get("scenario")
    if question_type == "scenario" and (not isinstance(scenario, str) or not scenario.strip()):
        return False
    reference = reference_answer.get("reference")
    key_points = reference_answer.get("key_points")
    if not isinstance(reference, str) or not reference.strip():
        return False
    if not isinstance(key_points, list) or not KEY_POINT_MIN <= len(key_points) <= KEY_POINT_MAX:
        return False
    return all(isinstance(point, str) and point.strip() for point in key_points)


def _shape_error(question_type: QuestionType, expected: str) -> ValidationError:
    """构造作答形状错误，details 只放安全字段。"""
    return ValidationError(
        "作答格式不正确",
        details={"field": "answers.answer_content", "question_type": question_type, "expected": expected},
    )
