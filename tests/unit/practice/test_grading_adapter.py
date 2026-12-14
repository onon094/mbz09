"""判分适配器测试：客观题本地判、主观题并行、异常转人工复核。"""

import json
from unittest.mock import AsyncMock

import pytest

import contexts.exam_grading.infrastructure.adapter as adapter_module
from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
from shared.common.exception.errors import UpstreamError

ESSAY_REFERENCE = {"reference": "参考要点", "key_points": ["要点一", "要点二", "要点三"]}


def item(question_id, question_type, content, reference, full_score=10.0):
    return {
        "question_id": question_id,
        "question_type": question_type,
        "content": content,
        "reference_answer": reference,
        "full_score": full_score,
    }


def grading_request(items, answers):
    return {"items": items, "answers": answers}


async def test_objective_questions_are_graded_locally(monkeypatch):
    llm = AsyncMock()
    monkeypatch.setattr(adapter_module, "ainvoke_llm", llm)
    adapter = ExamGradingAdapter()
    result = await adapter.grade(
        grading_request(
            [
                item(
                    "q1",
                    "indefinite",
                    {"stem": "题干", "options": ["A", "B", "C", "D"]},
                    {"correct_options": [0, 2]},
                ),
                item(
                    "q2",
                    "code",
                    {"stem": "题干", "code": "x = ___(1)___", "blanks": 2},
                    {"blanks": ["a", "b"]},
                ),
                item("q3", "essay", {"stem": "论述"}, ESSAY_REFERENCE),
            ],
            [
                {"question_id": "q1", "answer_content": [2, 0]},
                {"question_id": "q2", "answer_content": ["a", ""]},
                {"question_id": "q3", "answer_content": ""},
            ],
        )
    )
    by_id = {result_item["question_id"]: result_item for result_item in result["results"]}
    assert by_id["q1"]["score"] == 10.0
    assert by_id["q1"]["is_correct"] is True
    assert by_id["q2"]["score"] == 5.0
    assert by_id["q2"]["is_correct"] is False
    assert by_id["q3"]["score"] == 0.0
    assert by_id["q3"]["grading_status"] == "graded"
    # 空主观作答直接 0 分，不调用模型。
    llm.assert_not_awaited()


async def test_subjective_uses_model_and_clamps_score(monkeypatch):
    async def fake_llm(messages, temperature=None, *, source=None):
        assert "【批改】" in messages[0]["content"]
        return json.dumps({"score": 99, "feedback": "覆盖要点 2/3"})

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamGradingAdapter()
    result = await adapter.grade(
        grading_request(
            [item("q1", "essay", {"stem": "论述"}, ESSAY_REFERENCE)],
            [{"question_id": "q1", "answer_content": "学生作答"}],
        )
    )
    assert result["results"][0]["score"] == 10.0
    assert result["results"][0]["is_correct"] is True
    assert result["results"][0]["feedback"] == "覆盖要点 2/3"


async def test_model_failure_becomes_manual_review_with_null_score(monkeypatch):
    async def fake_llm(messages, temperature=None, *, source=None):
        raise RuntimeError("timeout")

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamGradingAdapter()
    result = await adapter.grade(
        grading_request(
            [item("q1", "scenario", {"stem": "场景", "scenario": "描述"}, ESSAY_REFERENCE)],
            [{"question_id": "q1", "answer_content": "学生作答"}],
        )
    )
    first = result["results"][0]
    assert first["grading_status"] == "manual_review"
    assert first["score"] is None
    assert first["is_correct"] is None
    assert "人工复核" in first["feedback"]


async def test_invalid_model_json_becomes_manual_review(monkeypatch):
    async def fake_llm(messages, temperature=None, *, source=None):
        return "这不是 JSON"

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamGradingAdapter()
    result = await adapter.grade(
        grading_request(
            [item("q1", "essay", {"stem": "论述"}, ESSAY_REFERENCE)],
            [{"question_id": "q1", "answer_content": "学生作答"}],
        )
    )
    assert result["results"][0]["grading_status"] == "manual_review"
    assert result["results"][0]["score"] is None


async def test_missing_answer_is_graded_zero_not_manual_review(monkeypatch):
    monkeypatch.setattr(adapter_module, "ainvoke_llm", AsyncMock())
    adapter = ExamGradingAdapter()
    result = await adapter.grade(
        grading_request(
            [
                item(
                    "q1",
                    "indefinite",
                    {"stem": "题干", "options": ["A", "B", "C", "D"]},
                    {"correct_options": [0]},
                ),
                item("q2", "essay", {"stem": "论述"}, ESSAY_REFERENCE),
            ],
            [],
        )
    )
    assert result["results"][0]["score"] == 0.0
    assert result["results"][1]["score"] == 0.0
    assert result["results"][1]["feedback"] == "未作答"
    assert all(item["grading_status"] == "graded" for item in result["results"])


async def test_invalid_grading_request_raises_upstream():
    adapter = ExamGradingAdapter()
    with pytest.raises(UpstreamError):
        await adapter.grade({"items": []})
