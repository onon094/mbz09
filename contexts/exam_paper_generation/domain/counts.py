"""出题题量映射（纯函数）。

本文件属于 exam_paper_generation 的 domain 层，按设计说明书 §8.3.1 把素材总字符数
映射为四类题量。练习分三档，考试固定 20/5/1/1；代码题是否真正生成由
``allocate`` 结合代码块门禁决定，这里先给出计划值。
"""

from typing import Any

# 练习三档上界：<1500 / 1500–4000 / >4000（含下界，右边界见 plan_counts）。
PRACTICE_TIER_LIMITS: tuple[int, ...] = (1500, 4000)
# 各档题量：(不定项, 论述, 场景, 代码)。
_PRACTICE_PLANS: tuple[tuple[int, int, int, int], ...] = (
    (10, 3, 1, 1),
    (12, 4, 1, 1),
    (15, 5, 1, 1),
)
# 章节考试固定题量（FR-037）。
EXAM_PLAN: tuple[int, int, int, int] = (20, 5, 1, 1)
# 合法模式。
VALID_MODES = ("practice", "chapter_exam")


def _plan_dict(indefinite: int, essay: int, scenario: int, code: int) -> dict[str, int]:
    """把四类题量组装成契约要求的 dict（含 total）。

    参数:
        indefinite: 不定项选择题数，非负整数。
        essay: 论述题数，非负整数。
        scenario: 场景题数，非负整数。
        code: 代码题数，非负整数。

    返回:
        dict[str, int]: 含五个键的题量计划。
    """
    return {
        "indefinite": indefinite,
        "essay": essay,
        "scenario": scenario,
        "code": code,
        "total": indefinite + essay + scenario + code,
    }


def plan_counts(total_chars: int, mode: str) -> dict[str, int]:
    """按模式与素材总字符数计算计划题量。

    参数:
        total_chars: 合并上下文的总字符数，非负整数；0 表示极短素材。
        mode: practice 或 chapter_exam。

    返回:
        dict[str, int]: indefinite/essay/code/scenario/total 五项。

    异常:
        ValueError: 模式非法或字符数不是非负整数（防止布尔值混入）。
    """
    if mode not in VALID_MODES:
        raise ValueError(f"未知出题模式：{mode}")
    if isinstance(total_chars, bool) or not isinstance(total_chars, int) or total_chars < 0:
        raise ValueError("total_chars 必须是非负整数")
    if mode == "chapter_exam":
        indefinite, essay, scenario, code = EXAM_PLAN
        return _plan_dict(indefinite, essay, scenario, code)
    # 边界口径：<1500 一档，1500–4000 二档（含 4000），>4000 三档。
    if total_chars < PRACTICE_TIER_LIMITS[0]:
        indefinite, essay, scenario, code = _PRACTICE_PLANS[0]
        return _plan_dict(indefinite, essay, scenario, code)
    if total_chars <= PRACTICE_TIER_LIMITS[1]:
        indefinite, essay, scenario, code = _PRACTICE_PLANS[1]
        return _plan_dict(indefinite, essay, scenario, code)
    indefinite, essay, scenario, code = _PRACTICE_PLANS[-1]
    return _plan_dict(indefinite, essay, scenario, code)


def normalize_counts(counts: Any) -> dict[str, int]:
    """校验并复制外部传入的题量 dict，避免生产者直接信任请求。

    参数:
        counts: 期望包含五个整数键的 dict。

    返回:
        dict[str, int]: 规范化后的题量；total 重新计算，不使用外部值。

    异常:
        ValueError: 缺键、类型非法或数值为负。
    """
    if not isinstance(counts, dict):
        raise ValueError("counts 必须是对象")
    values: dict[str, int] = {}
    for key in ("indefinite", "essay", "code", "scenario"):
        value = counts.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"counts.{key} 必须是非负整数")
        values[key] = value
    return _plan_dict(values["indefinite"], values["essay"], values["scenario"], values["code"])
