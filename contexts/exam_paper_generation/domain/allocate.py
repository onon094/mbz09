"""题型分配与代码块门禁（纯函数）。

本文件属于 exam_paper_generation 的 domain 层：场景题固定 1 道；代码题只在素材
存在 ≥15 行围栏代码块时保留 1 道，否则置 0 且不补题（FR-015）。
"""

import re

from contexts.exam_paper_generation.domain.blanking import extract_longest_code_block
from contexts.exam_paper_generation.domain.counts import _plan_dict

# 围栏代码块起始行，允许 ``` 或 ~~~，可带语言标记。
_FENCE_START = re.compile(r"^(?P<fence>`{3,}|~{3,})[^\n]*$", re.MULTILINE)
# 代码题门禁的最小行数（§8.3.2 / FR-015）。
MIN_CODE_LINES = 15


def fenced_code_blocks(text: str) -> list[str]:
    """提取全部围栏代码块正文。

    参数:
        text: 素材正文，可能不含代码围栏。

    返回:
        list[str]: 每个代码块的正文（不含围栏行），按出现顺序。
    """
    blocks: list[str] = []
    lines = (text or "").replace("\r\n", "\n").split("\n")
    fence: str | None = None  # 当前所在代码块的围栏标记，None 表示不在代码块内
    current: list[str] = []
    for line in lines:
        match = _FENCE_START.match(line.strip())
        if match:
            marker = match.group("fence")
            if fence is None:
                fence = marker
                current = []
                continue
            if line.strip().startswith(fence[0] * len(fence)):
                blocks.append("\n".join(current))
                fence = None
                current = []
                continue
        if fence is not None:
            current.append(line)
    if fence is not None:
        blocks.append("\n".join(current))
    return blocks


def code_line_count(code_block: str) -> int:
    """统计代码块的有效行数（忽略纯空行）。

    参数:
        code_block: 代码块正文。

    返回:
        int: 非空行数量，用于 15 行门禁。
    """
    return sum(1 for line in code_block.split("\n") if line.strip())


def has_code_block(text: str, min_lines: int = MIN_CODE_LINES) -> bool:
    """判断素材是否含 ≥15 行围栏代码块。

    参数:
        text: 单条素材正文。
        min_lines: 最小有效行数，默认 15。

    返回:
        bool: 存在满足条件的代码块返回 True。
    """
    return any(code_line_count(block) >= min_lines for block in fenced_code_blocks(text))


def allocate_counts(counts: dict[str, int], code_available: bool) -> dict[str, int]:
    """在题量计划上应用代码题门禁与场景题固定规则。

    参数:
        counts: plan_counts 或请求携带的题量 dict。
        code_available: 素材中是否存在 ≥15 行围栏代码块。

    返回:
        dict[str, int]: 调整后的题量；场景固定 1 道，代码不可用时为 0。
    """
    return _plan_dict(
        indefinite=max(0, int(counts.get("indefinite", 0))),
        essay=max(0, int(counts.get("essay", 0))),
        scenario=1,
        code=1 if code_available and int(counts.get("code", 0)) > 0 else 0,
    )


def extract_code_source(items: list[dict]) -> tuple[dict, str] | None:
    """挑选含最长合格围栏代码块的素材条目。

    参数:
        items: 生产者清洗后的素材列表，每项含 content 等字段。

    返回:
        tuple[dict, str] | None: (素材条目, 代码块正文)；没有合格代码块时返回 None。
    """
    best_item: dict | None = None
    best_code = ""
    for item in items:
        code = extract_longest_code_block(str(item.get("content") or ""))
        if code is None:
            continue
        if len(code) > len(best_code):
            best_item, best_code = item, code
    if best_item is None:
        return None
    return best_item, best_code
