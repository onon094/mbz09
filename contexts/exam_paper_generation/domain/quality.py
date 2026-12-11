"""出题质量确定性校验（纯函数）。

本文件属于 exam_paper_generation 的 domain 层，只做不依赖模型、数据库和网络的
质量判断：选项/评分要点是否重复、解析是否过短、两道题干是否近似、评审证据是否
能在素材中找到。真正调用评审模型、决定丢弃或保留的编排在 infrastructure/quality.py。

这些规则不能证明题目事实正确，只能拦截明显的坏题；语义幻觉必须由 LLM 评审和
人工抽样复核兜底。
"""

import re
from dataclasses import dataclass
from typing import Any

# 解析至少要有这么多字符，避免模型只写“略”“解析”或空字符串。
MIN_EXPLANATION_CHARS = 8
# 两道题归一化后的字符 3-gram Jaccard 相似度达到该值即视为近似重复。
NEAR_DUPLICATE_THRESHOLD = 0.92
# 题干太短时 Jaccard 不稳定，不做近似判断。
NEAR_DUPLICATE_MIN_CHARS = 12
# 单条证据短句至少要有这么多字符，避免“对”“错”这类无意义引用。
EVIDENCE_MIN_CHARS = 8
# 每道题最多允许几条证据短句。
MAX_EVIDENCE_ITEMS = 3
# 空白、标点和下划线不参与质量比较；中文和英文数字保留。
_MATCH_NOISE = re.compile(r"[\s\W_]+", re.UNICODE)
# 常见提问套话；去掉后比较题干核心内容，避免“关于/下列”造成虚假相似。
_QUESTION_PREFIXES = (
    "下列关于",
    "关于",
    "对于",
    "下列说法",
    "以下说法",
    "以下",
    "请",
    "简述",
    "试述",
    "论述",
    "分析",
    "说明",
    "比较",
    "解释",
)


@dataclass(frozen=True)
class QualityDrop:
    """一条被质量规则判定为不可用的题目。

    参数:
        question: 规范化后的题目 dict，仍保留内部素材下标。
        reasons: 命中原因列表，如 ``duplicate_options``；用于日志和测试。
    """

    question: dict[str, Any]
    reasons: tuple[str, ...]


def normalize_choice_text(text: str) -> str:
    """归一化选项或评分要点，用于判断是否重复。

    参数:
        text: 选项/要点的原始文本。

    返回:
        str: 去掉空白、标点和下划线后的文本，英文转小写。
    """
    return _MATCH_NOISE.sub("", str(text)).lower()


def normalize_stem_text(text: str) -> str:
    """归一化题干，用于近似重复比较。

    参数:
        text: 题干原文。

    返回:
        str: 去掉空白/标点和常见提问套话后的题干核心。
    """
    normalized = _MATCH_NOISE.sub("", str(text)).lower()
    for prefix in _QUESTION_PREFIXES:
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix) :]
            break
    return normalized


def stem_ngrams(text: str) -> set[str]:
    """把题干切成字符 3-gram 集合。

    参数:
        text: 已归一化的题干。

    返回:
        set[str]: 3-gram 集合；文本不足 3 个字符时返回空集合。
    """
    if len(text) < 3:
        return set()
    return {text[index : index + 3] for index in range(len(text) - 2)}


def is_near_duplicate(first: str, second: str) -> bool:
    """判断两个题干是否近似重复。

    参数:
        first: 第一个题干。
        second: 第二个题干。

    返回:
        bool: 归一化后太短返回 False；完全相等或 3-gram Jaccard 达到阈值返回 True。
    """
    left = normalize_stem_text(first)
    right = normalize_stem_text(second)
    if min(len(left), len(right)) < NEAR_DUPLICATE_MIN_CHARS:
        return False
    if left == right:
        return True
    left_grams = stem_ngrams(left)
    right_grams = stem_ngrams(right)
    if not left_grams or not right_grams:
        return False
    union = left_grams | right_grams
    if not union:
        return False
    return len(left_grams & right_grams) / len(union) >= NEAR_DUPLICATE_THRESHOLD


def check_deterministic_quality(
    question_type: str,
    content: Any,
    reference_answer: Any,
    explanation: Any,
) -> list[str]:
    """执行零模型调用的确定性质量检查。

    参数:
        question_type: 题型枚举。
        content: 题目 content JSON。
        reference_answer: 题目参考答案 JSON。
        explanation: 解析文本，可为 None。

    返回:
        list[str]: 命中的原因列表；空列表表示通过。
    """
    if not isinstance(content, dict) or not isinstance(reference_answer, dict):
        return ["invalid_shape"]

    issues: list[str] = []
    if not isinstance(explanation, str) or len(explanation.strip()) < MIN_EXPLANATION_CHARS:
        issues.append("explanation_too_short")

    if question_type == "indefinite":
        options = content.get("options")
        if isinstance(options, list):
            normalized = [
                normalize_choice_text(option)
                for option in options
                if isinstance(option, str) and option.strip()
            ]
            if len(normalized) == len(options) and len(set(normalized)) != len(normalized):
                issues.append("duplicate_options")
    elif question_type in {"essay", "scenario"}:
        key_points = reference_answer.get("key_points")
        if isinstance(key_points, list):
            normalized = [
                normalize_choice_text(point)
                for point in key_points
                if isinstance(point, str) and point.strip()
            ]
            if len(normalized) == len(key_points) and len(set(normalized)) != len(normalized):
                issues.append("duplicate_key_points")
    return issues


def compact_for_evidence(text: str) -> str:
    """压缩证据文本，忽略空白和标点差异。

    参数:
        text: 素材或评审证据原文。

    返回:
        str: 去掉空白、标点和下划线后的文本，仅保留可比较的内容字符。
    """
    return _MATCH_NOISE.sub("", str(text))


def verify_evidence(evidence: Any, source_text: str) -> bool:
    """校验评审证据是否逐字来自素材。

    参数:
        evidence: 评审返回的证据列表，应为 1–3 条字符串。
        source_text: 该题对应的素材片段。

    返回:
        bool: 证据数量和长度合法，且每条都能在素材中找到时返回 True。
    """
    if not isinstance(evidence, list) or not 1 <= len(evidence) <= MAX_EVIDENCE_ITEMS:
        return False
    compact_source = compact_for_evidence(source_text)
    if not compact_source:
        return False
    for item in evidence:
        if not isinstance(item, str):
            return False
        compact_item = compact_for_evidence(item)
        if len(compact_item) < EVIDENCE_MIN_CHARS:
            return False
        if compact_item not in compact_source:
            return False
    return True
