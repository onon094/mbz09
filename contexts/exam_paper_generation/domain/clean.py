"""Markdown 素材清洗（纯函数）。

本文件属于 exam_paper_generation 的 domain 层，处理 PDF 硬换行、OCR 碎片、
项目符号残留、箭头、孤立引用、图表占位符与独行编号；保留标题和围栏代码块，
供题量统计与提示词使用。规则见设计说明书 §8.3.3。
"""

import re

# 中文表意字符，用于区分英文碎片行。
_CJK = re.compile(r"[\u4e00-\u9fff]")
# 项目符号/箭头/占位符，行首残留直接去掉。
_BULLET_PREFIX = re.compile(r"^[\s\u2022\u25cf\u25aa\u25e6\u00b7\u25a1\u25a0]+")
_ARROW_PREFIX = re.compile(r"^[\s\u2192\u279c\u2794\u27a1\u27a2\u21d2]+")
# 只有图表占位符的行。
_PLACEHOLDER_ONLY = re.compile(r"^[\s\u25a1\u2022\u25cf\u25aa\u25e6\u00b7]+$")
# 孤立引用：单独成行的 [1]、【1】、图1、表 1。
_ISOLATED_REFERENCE = re.compile(
    r"^\s*(?:\[\d+\]|【\d+】|\(\d+\)|（\d+）|图\s*\d+(?:[-–]\d+)?|表\s*\d+(?:[-–]\d+)?)\s*$"
)
# 单独的编号行，如 "1."、"2、"、"3"。
_ISOLATED_NUMBER = re.compile(r"^\s*\d{1,3}[.、)]?\s*$")
# 标题、列表、表格、引用等结构化行，不参与硬换行合并。
_STRUCTURED_LINE = re.compile(r"^\s*(?:#{1,6}\s|[-*+]\s|\d+[.、)]\s|\||>|```|~~~)")
# 句末标点（含右引号/右括号），出现时说明上一行是完整句子，不合并。
_SENTENCE_END = re.compile(r"[。！？；：.!?;:][”’\"'）)]?$")
# 围栏起始行。
_FENCE = re.compile(r"^\s*(?:`{3,}|~{3,})")


def clean_markdown(text: str) -> str:
    """清洗单条课程正文，返回适合出题的 Markdown。

    参数:
        text: 原始正文，可能含 PDF 硬换行与 OCR 噪声。

    返回:
        str: 清洗后的正文；空输入返回空字符串。围栏代码块内容原样保留。
    """
    if not text:
        return ""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    kept: list[str] = []
    in_fence = False  # 是否位于围栏代码块内，代码行不做任何文本清洗
    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if _FENCE.match(stripped):
            in_fence = not in_fence
            kept.append(line)
            continue
        if in_fence:
            kept.append(line)
            continue
        normalized = _clean_line(stripped)
        if normalized is None:
            continue
        kept.append(normalized)
    merged = _merge_hard_breaks(kept)
    return _compress_blank_lines(merged)


def _clean_line(line: str) -> str | None:
    """清洗代码块外的单行；返回 None 表示该行是噪声应删除。

    参数:
        line: 已去掉首尾空白的单行文本。

    返回:
        str | None: 保留的文本（可为空字符串表示空行），None 表示删除。
    """
    if not line:
        return ""
    had_bullet = bool(_BULLET_PREFIX.match(line))
    line = _BULLET_PREFIX.sub("", line).strip()
    line = _ARROW_PREFIX.sub("", line).strip()
    if not line or _PLACEHOLDER_ONLY.match(line):
        return None
    if _ISOLATED_REFERENCE.match(line) or _ISOLATED_NUMBER.match(line):
        return None
    if _is_english_fragment(line):
        return None
    # 项目符号改成 Markdown 列表，既去掉残留符号，又避免被硬换行合并进上一段。
    return f"- {line}" if had_bullet else line


def _is_english_fragment(line: str) -> bool:
    """判断是否为 OCR 产生的孤立英文碎片/单词行。

    参数:
        line: 单行文本。

    返回:
        bool: 纯 ASCII、最多两个词、长度不超过 40、以大写字母开头且不含中文时
        视为碎片；小写开头的短句可能是正常续写，保留。
    """
    if _CJK.search(line) or _STRUCTURED_LINE.match(line):
        return False
    if len(line) > 40:
        return False
    tokens = line.split()
    if not tokens or len(tokens) > 2:
        return False
    if not line[:1].isupper():
        return False
    return all(token.isascii() for token in tokens)


def _merge_hard_breaks(lines: list[str]) -> list[str]:
    """合并 PDF 硬换行：上一行不是句末且不是结构化行时并入下一行。

    围栏代码块内（以及围栏行本身）逐行原样保留，绝不合并。

    参数:
        lines: 已清洗的单行列表，空字符串表示空行。

    返回:
        list[str]: 重新按段落组织的行列表。
    """
    merged: list[str] = []
    in_fence = False  # 是否位于围栏代码块内
    for line in lines:
        stripped = line.strip()
        if _FENCE.match(stripped):
            in_fence = not in_fence
            merged.append(line)
            continue
        if in_fence:
            merged.append(line)
            continue
        if not merged:
            merged.append(line)
            continue
        previous = merged[-1]
        if _can_merge(previous, line):
            separator = " " if _needs_space(previous, line) else ""
            merged[-1] = f"{previous}{separator}{line}"
            continue
        merged.append(line)
    return merged


def _can_merge(previous: str, current: str) -> bool:
    """判断两行是否应合并为同一段。

    参数:
        previous: 上一行文本。
        current: 当前行文本。

    返回:
        bool: 上一行非空、非结构化且非句末，当前行非空且非结构化时返回 True。
    """
    if not previous.strip() or not current.strip():
        return False
    if _STRUCTURED_LINE.match(previous) or _STRUCTURED_LINE.match(current):
        return False
    if _SENTENCE_END.search(previous):
        return False
    # 单行过短时多为标题或残片，强行合并会破坏语义，保守跳过。
    return len(previous.strip()) >= 8


def _needs_space(previous: str, current: str) -> bool:
    """判断合并两行时是否需要插入空格。

    参数:
        previous: 上一行最后一个非空字符所在文本。
        current: 当前行文本。

    返回:
        bool: 两侧都是 ASCII 字母数字时插入空格，中文直接拼接。
    """
    left = previous.rstrip()[-1:] or ""
    right = current.lstrip()[:1] or ""
    return left.isascii() and right.isascii() and left.isalnum() and right.isalnum()


def _compress_blank_lines(lines: list[str]) -> str:
    """压缩连续空行，最多保留一个空行，并去掉首尾空白。

    参数:
        lines: 合并后的行列表。

    返回:
        str: 最终清洗文本。
    """
    output: list[str] = []
    blank_count = 0  # 连续空行计数
    for line in lines:
        if line.strip():
            blank_count = 0
            output.append(line)
            continue
        blank_count += 1
        if blank_count <= 1:
            output.append("")
    return "\n".join(output).strip()
