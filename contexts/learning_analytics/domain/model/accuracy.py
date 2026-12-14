"""正确率值对象。

口径来源：需求规格 §8.4.2 / §8.4.3
- 整体正确率 = 已判分作答中答对数 / 已判分作答数
- 薄弱点阈值 60%，严格小于才算薄弱

「无样本」用 None 表达，绝不返回 0 —— 否则前端会把「没做题」显示成「0%」。
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from ..error import InvalidMetricError

#: 对外口径统一 2 位小数（D07/D09）：0.1176 → 0.12。
#: 内部加权仍用 Decimal 全精度计算，只在构造值对象时量化。
_PRECISION = Decimal("0.01")


@dataclass(frozen=True)
class Accuracy:
    """取值 0~1 的正确率；None 表示无样本。"""

    value: Decimal | None

    def __post_init__(self) -> None:
        if self.value is None:
            return
        if not isinstance(self.value, Decimal):
            raise InvalidMetricError("Accuracy.value 必须是 Decimal")
        if self.value < 0 or self.value > 1:
            raise InvalidMetricError("Accuracy 必须在 0~1 之间")

    # ---------------------------------------------------------------- 构造
    @classmethod
    def of(cls, correct: int, total: int) -> Accuracy:
        """按「答对数 / 总数」构造；总数为 0 时返回无样本。"""
        if correct < 0 or total < 0:
            raise InvalidMetricError("计数不能为负")
        if correct > total:
            raise InvalidMetricError("答对数不能大于总数")
        if total == 0:
            return cls(None)
        raw = Decimal(correct) / Decimal(total)
        return cls(raw.quantize(_PRECISION, rounding=ROUND_HALF_UP))

    @classmethod
    def weighted(cls, parts: list[WeightedPart]) -> Accuracy:
        """加权正确率：把权重打到分子分母上，而不是「先算比例再平均」。

        accuracy = Σ(correct × w) / Σ(total × w)
        """
        total_weighted = sum((p.total * p.weight for p in parts), Decimal(0))
        if total_weighted <= 0:
            return cls(None)
        correct_weighted = sum((p.correct * p.weight for p in parts), Decimal(0))
        raw = correct_weighted / total_weighted
        return cls(raw.quantize(_PRECISION, rounding=ROUND_HALF_UP))

    # ---------------------------------------------------------------- 判定
    @property
    def is_empty(self) -> bool:
        return self.value is None

    def is_below(self, threshold: Decimal) -> bool:
        """严格小于。正好等于阈值不算薄弱（§8.4.4）。"""
        return self.value is not None and self.value < threshold

    def to_text(self) -> str:
        """用于兜底话术的百分比文本，如 '42%'。"""
        if self.value is None:
            return "暂无数据"
        return f"{(self.value * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP)}%"


@dataclass(frozen=True)
class WeightedPart:
    """一组加权输入：某来源（练习/考试）的答对数、总数与权重。"""

    correct: int
    total: int
    weight: Decimal = Decimal("1")

    def __post_init__(self) -> None:
        if self.correct < 0 or self.total < 0:
            raise InvalidMetricError("计数不能为负")
        if self.correct > self.total:
            raise InvalidMetricError("答对数不能大于总数")
        if self.weight < 0:
            raise InvalidMetricError("权重不能为负")
