"""L0 精确缓存规范化、缓存 Key 构造与按需上下文改写判定。"""

import hashlib
import re
import unicodedata

_WHITESPACE_RE = re.compile(r"\s+")
_ANAPHORA_CUES = (
    "它",
    "它们",
    "这个",
    "那个",
    "这种",
    "那种",
    "这",
    "那",
    "上述",
    "上面",
    "前面",
    "刚才",
    "上一个",
    "上一节",
    "再举个例子",
    "展开说说",
    "详细说说",
    "为什么呢",
    "怎么写",
    "那如果",
)


def normalize_question_l0(question: str) -> str:
    """L0 规范化：全半角统一、去首尾空白、折叠连续空白；保留原标点以免误命中。"""
    normalized = unicodedata.normalize("NFKC", question)
    normalized = _WHITESPACE_RE.sub(" ", normalized).strip()
    return normalized


def build_l0_cache_key(
    *,
    course_id: str,
    kb_version: str,
    prompt_version: str,
    normalized_question: str,
) -> str:
    """按课程、知识库版本、提示词版本与规范化问题摘要生成隔离缓存键。"""
    digest = hashlib.sha256(normalized_question.encode("utf-8")).hexdigest()
    return f"teaching:l0:{course_id}:{kb_version}:{prompt_version}:{digest}"


def needs_context_rewrite(question: str, *, has_history: bool) -> bool:
    """判断问题是否含糊或依赖多轮上文；意思明确的问题直接进检索。"""
    if not has_history:
        return False
    cleaned = normalize_question_l0(question)
    if not cleaned:
        return False
    if any(cue in cleaned for cue in _ANAPHORA_CUES):
        return True
    # 极短追问（如“还有吗？”“举例”）通常缺少独立检索主语
    return len(cleaned) <= 6
