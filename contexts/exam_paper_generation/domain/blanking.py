"""代码题确定性挖空（纯函数）。

本文件属于 exam_paper_generation 的 domain 层：只取最长且 ≥15 行的围栏代码块，
挖 1–3 个核心标识符，占位符 ``___(1)___`` 按位置连续编号，答案取原文 token。
不调用模型、同一输入同一输出；找不到可挖标识符时返回 None，由适配器记 warning。
"""

import re
from collections import Counter

# 围栏代码块：开围栏行可带语言标记，闭围栏必须同字符同长度。
_FENCED_BLOCK = re.compile(
    r"(?ms)^(?P<fence>`{3,}|~{3,})[^\n]*\n(?P<code>.*?)^(?P=fence)[ \t]*$"
)
# Python 关键字不挖空，避免把语法结构当答案。
PYTHON_KEYWORDS = frozenset(
    ["False", "None", "True", "and", "as", "assert", "async", "await", "break", "class", "continue", "def", "del", "elif", "else", "except", "finally", "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try", "while", "with", "yield"]
)
# 合法的 Python 标识符。
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# 导入行整体屏蔽，避免挖到模块名/导入符号。
_IMPORT_LINE = re.compile(r"^\s*(?:from\s+\S+\s+import\b|import\b)")
# 代码题门禁最小有效行数。
MIN_CODE_LINES = 15
# 最多挖空数量（§8.3.4）。
MAX_BLANKS = 3
# 占位符模板。
BLANK_TEMPLATE = "___({number})___"


def extract_longest_code_block(text: str, min_lines: int = MIN_CODE_LINES) -> str | None:
    """取最长且满足行数门槛的围栏代码块正文。

    参数:
        text: 素材正文。
        min_lines: 最小有效行数，默认 15。

    返回:
        str | None: 代码块正文；没有合格代码块时返回 None。
    """
    candidates = [match.group("code") for match in _FENCED_BLOCK.finditer(text or "")]
    qualified = [code for code in candidates if _effective_lines(code) >= min_lines]
    if not qualified:
        return None
    # max 在长度相同时返回第一个，保证同输入同输出。
    return max(qualified, key=lambda code: (_effective_lines(code), len(code)))


def _effective_lines(code: str) -> int:
    """统计代码块非空行数。

    参数:
        code: 代码块正文。

    返回:
        int: 非空行数量。
    """
    return sum(1 for line in code.split("\n") if line.strip())


def blank_code_block(code: str) -> dict | None:
    """对给定代码块挖空，返回 content/reference_answer/explanation。

    参数:
        code: 代码块正文，通常来自 extract_longest_code_block。

    返回:
        dict | None: 含 content、reference_answer、explanation 三键的题目片段；
        没有可挖标识符时返回 None。

    副作用:
        无；不调用模型、不写库。
    """
    masked = _mask_non_code(code)
    candidates = _identifier_candidates(masked)
    if not candidates:
        return None
    chosen = candidates[:MAX_BLANKS]
    occurrences: list[tuple[int, str]] = []  # (首次出现位置, 原文 token)
    for token in chosen:
        position = masked.find(token)
        if position >= 0:
            occurrences.append((position, token))
    if not occurrences:
        return None
    occurrences.sort(key=lambda item: item[0])
    answers = [token for _, token in occurrences]
    blanked = _apply_placeholders(code, occurrences)
    if blanked is None:
        return None
    if len(answers) == 1:
        stem = "阅读以下代码，补全 ___(1)___ 处的空缺。"
    else:
        last_placeholder = BLANK_TEMPLATE.format(number=len(answers))
        stem = f"阅读以下代码，补全 ___(1)___ 至 {last_placeholder} 共 {len(answers)} 处空缺。"
    return {
        "content": {"stem": stem, "code": blanked, "blanks": len(answers)},
        "reference_answer": {"blanks": answers},
        "explanation": "空缺处应填入代码块中对应的标识符。",
    }


def _apply_placeholders(code: str, occurrences: list[tuple[int, str]]) -> str | None:
    """按位置从右到左替换占位符，返回挖空后的代码。

    参数:
        code: 原始代码块。
        occurrences: (位置, token) 列表，按位置升序排列。

    返回:
        str | None: 挖空后的代码；位置与原文不一致时返回 None。
    """
    result = code
    for number, (position, token) in reversed(list(enumerate(occurrences, start=1))):
        if result[position : position + len(token)] != token:
            return None
        result = (
            result[:position]
            + BLANK_TEMPLATE.format(number=number)
            + result[position + len(token) :]
        )
    return result


def _mask_non_code(code: str) -> str:
    """把字符串字面量、注释与 import 行替换为等长空格，保留换行与位置。

    参数:
        code: 代码块正文。

    返回:
        str: 与原文等长的掩码文本，用于安全地选择标识符位置。
    """
    masked_lines: list[str] = []
    for line in code.split("\n"):
        if _IMPORT_LINE.match(line):
            masked_lines.append(" " * len(line))
            continue
        masked_lines.append(_mask_line(line))
    return "\n".join(masked_lines)


def _mask_line(line: str) -> str:
    """屏蔽单行中的字符串与注释内容。

    参数:
        line: 单行代码。

    返回:
        str: 等长掩码文本。
    """
    characters = list(line)
    quote: str | None = None  # 当前字符串引号；None 表示不在字符串内
    index = 0
    while index < len(characters):
        character = line[index]
        if quote is not None:
            characters[index] = " "
            if character == "\\" and index + 1 < len(characters):
                characters[index + 1] = " "
                index += 2
                continue
            if character == quote:
                quote = None
            index += 1
            continue
        if character in "\"'":
            quote = character
            characters[index] = " "
            index += 1
            continue
        if character == "#":
            for comment_index in range(index, len(characters)):
                characters[comment_index] = " "
            break
        index += 1
    return "".join(characters)


def _identifier_candidates(masked: str) -> list[str]:
    """从掩码文本中挑选出现次数最多的核心标识符。

    参数:
        masked: 已屏蔽字符串/注释/导入行的代码文本。

    返回:
        list[str]: 按（出现次数降序、首次位置升序）排序的候选标识符，
        最多返回 MAX_BLANKS 个。
    """
    counts: Counter[str] = Counter()
    first_position: dict[str, int] = {}
    for match in _IDENTIFIER.finditer(masked):
        token = match.group(0)
        if len(token) < 3 or token in PYTHON_KEYWORDS or token.strip("_") == "":
            continue
        counts[token] += 1
        first_position.setdefault(token, match.start())
    ordered = sorted(counts, key=lambda token: (-counts[token], first_position[token]))
    return ordered[:MAX_BLANKS]
