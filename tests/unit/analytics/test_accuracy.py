"""Accuracy 值对象：口径与边界。"""

from __future__ import annotations

from decimal import Decimal

import pytest

from contexts.learning_analytics.domain.error import InvalidMetricError
from contexts.learning_analytics.domain.model.accuracy import Accuracy, WeightedPart


def test_of_computes_ratio() -> None:
    assert Accuracy.of(3, 4).value == Decimal("0.7500")


def test_of_returns_empty_when_no_sample() -> None:
    acc = Accuracy.of(0, 0)
    assert acc.is_empty
    assert acc.value is None


def test_of_rejects_invalid_counts() -> None:
    with pytest.raises(InvalidMetricError):
        Accuracy.of(3, 2)
    with pytest.raises(InvalidMetricError):
        Accuracy.of(-1, 2)


def test_is_below_is_strict() -> None:
    """正好 60% 不算薄弱点（§8.4.4）。"""
    threshold = Decimal("0.6")
    assert Accuracy.of(3, 5).is_below(threshold) is False
    assert Accuracy.of(2, 5).is_below(threshold) is True


def test_empty_is_never_below() -> None:
    assert Accuracy.of(0, 0).is_below(Decimal("0.6")) is False


def test_weighted_applies_weight_to_numerator_and_denominator() -> None:
    """加权必须打在分子分母上，不能两个比例取平均。"""
    acc = Accuracy.weighted(
        [
            WeightedPart(correct=60, total=100, weight=Decimal("1")),
            WeightedPart(correct=2, total=5, weight=Decimal("2")),
        ]
    )
    # (60*1 + 2*2) / (100*1 + 5*2) = 64/110
    assert acc.value == Decimal("0.58")  # D07：对外 2 位小数


def test_weighted_differs_from_naive_average() -> None:
    acc = Accuracy.weighted(
        [
            WeightedPart(correct=60, total=100, weight=Decimal("1")),
            WeightedPart(correct=2, total=5, weight=Decimal("2")),
        ]
    )
    naive = (Decimal("0.6") + Decimal("0.4")) / 2
    assert acc.value != naive


def test_weighted_with_all_zero_weights_is_empty() -> None:
    acc = Accuracy.weighted(
        [WeightedPart(correct=1, total=2, weight=Decimal("0"))]
    )
    assert acc.is_empty


def test_to_text_formats_percent() -> None:
    assert Accuracy.of(2, 5).to_text() == "40%"
    assert Accuracy.of(0, 0).to_text() == "暂无数据"
