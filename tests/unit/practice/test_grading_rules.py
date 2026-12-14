"""客观题判分与主观题口径测试（domain，无 IO）。"""

import pytest

from contexts.exam_grading.domain.objective import (
    grade_code,
    grade_indefinite,
    grade_objective,
)
from contexts.exam_grading.domain.scoring import (
    clamp_score,
    manual_review_result,
    subjective_is_correct,
)


def test_indefinite_requires_exact_set():
    assert grade_indefinite([0, 2], [2, 0], 10.0) == (True, 10.0, "正确")
    assert grade_indefinite([0], [0, 2], 10.0)[:2] == (False, 0.0)
    assert grade_indefinite([0, 1, 2], [0, 2], 10.0)[:2] == (False, 0.0)
    assert grade_indefinite([], [0, 2], 10.0) == (False, 0.0, "未作答")


def test_code_ratio_scoring_and_case_sensitivity():
    correct, score, feedback = grade_code(["len(arr)", "x"], ["len(arr)", "x"], 10.0)
    assert (correct, score) == (True, 10.0)
    assert "全部正确" in feedback

    correct, score, _ = grade_code(["len(arr)", "X"], ["len(arr)", "x"], 10.0)
    assert correct is False
    assert score == 5.0

    correct, score, _ = grade_code([" len(arr) ", "x", "ignored"], ["len(arr)", "x"], 10.0)
    assert (correct, score) == (True, 10.0)

    assert grade_code([], ["len(arr)"], 10.0)[:2] == (False, 0.0)
    assert grade_code(["   "], ["   "], 10.0)[:2] == (False, 0.0)


def test_grade_objective_dispatch_and_unknown_type():
    assert grade_objective(
        "indefinite", [1], {"correct_options": [1]}, 10.0
    )[:2] == (True, 10.0)
    with pytest.raises(ValueError):
        grade_objective("essay", "文本", {}, 10.0)


def test_clamp_score_and_threshold():
    assert clamp_score(12, 10) == 10.0
    assert clamp_score(-3, 10) == 0.0
    assert clamp_score(6.25, 10) == 6.25
    with pytest.raises(ValueError):
        clamp_score(1, 0)
    assert subjective_is_correct(6.0, 10.0) is True
    assert subjective_is_correct(5.5, 10.0) is False
    assert subjective_is_correct(None, 10.0) is None


def test_manual_review_never_writes_zero():
    result = manual_review_result("q1")
    assert result["grading_status"] == "manual_review"
    assert result["score"] is None
    assert result["is_correct"] is None
    assert "人工复核" in result["feedback"]
