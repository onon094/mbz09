"""题量映射边界测试（domain，无 IO）。"""

import pytest

from contexts.exam_paper_generation.domain.counts import normalize_counts, plan_counts


@pytest.mark.parametrize(
    ("total_chars", "indefinite", "essay", "scenario", "code", "total"),
    [
        (0, 10, 3, 1, 1, 15),
        (1499, 10, 3, 1, 1, 15),
        (1500, 12, 4, 1, 1, 18),
        (4000, 12, 4, 1, 1, 18),
        (4001, 15, 5, 1, 1, 22),
        (30000, 15, 5, 1, 1, 22),
    ],
)
def test_practice_tier_boundaries(total_chars, indefinite, essay, scenario, code, total):
    plan = plan_counts(total_chars, "practice")
    assert plan == {
        "indefinite": indefinite,
        "essay": essay,
        "scenario": scenario,
        "code": code,
        "total": total,
    }


def test_exam_counts_are_fixed():
    assert plan_counts(300, "chapter_exam") == {
        "indefinite": 20,
        "essay": 5,
        "scenario": 1,
        "code": 1,
        "total": 27,
    }
    assert plan_counts(30000, "chapter_exam")["total"] == 27


@pytest.mark.parametrize("total_chars", [-1, 1.5, True, "100"])
def test_invalid_char_count_rejected(total_chars):
    with pytest.raises(ValueError):
        plan_counts(total_chars, "practice")


def test_invalid_mode_rejected():
    with pytest.raises(ValueError):
        plan_counts(100, "quiz")


def test_normalize_counts_recomputes_total_and_rejects_bad_values():
    assert normalize_counts(
        {"indefinite": 2, "essay": 1, "code": 1, "scenario": 1, "total": 999}
    ) == {"indefinite": 2, "essay": 1, "code": 1, "scenario": 1, "total": 5}
    with pytest.raises(ValueError):
        normalize_counts({"indefinite": -1, "essay": 0, "code": 0, "scenario": 0})
