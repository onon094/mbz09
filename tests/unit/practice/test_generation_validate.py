"""出题结果解析/校验与适配器降级测试。"""

import json

import pytest

import contexts.exam_paper_generation.infrastructure.adapter as adapter_module
from contexts.exam_paper_generation.domain.prompts import build_generation_messages
from contexts.exam_paper_generation.domain.validate import (
    clean_explanation,
    normalize_question,
    normalize_questions,
    parse_json_object,
)
from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
from shared.common.exception.errors import UpstreamError

ITEMS = [
    {"video_id": "v1", "chapter_id": "c1", "title": "标题1"},
    {"video_id": "v2", "chapter_id": "c2", "title": "标题2"},
]


def generate_request(counts, items=None, mode="practice"):
    return {
        "mode": mode,
        "course_id": "course-1",
        "chapter_id": "c1",
        "counts": counts,
        "items": items
        or [
            {
                "video_id": "v1",
                "chapter_id": "c1",
                "title": "标题1",
                "content": "内容" * 300,
                "summary": "摘要",
                "duration_seconds": 10.0,
            }
        ],
    }


def test_parse_json_object_tolerates_fences_and_extra_text():
    payload = '```json\n{"questions": [], "warnings": []}\n```'
    assert parse_json_object(payload) == {"questions": [], "warnings": []}
    assert parse_json_object('前缀 {"ok": true} 后缀') == {"ok": True}
    assert parse_json_object("not json") is None


def test_clean_explanation_removes_source_reference_prefix():
    assert (
        clean_explanation("素材指出，注意力机制通过 Query 加权。")
        == "注意力机制通过 Query 加权。"
    )
    assert clean_explanation("根据上述材料，Q、K、V 同源。") == "Q、K、V 同源。"
    assert clean_explanation("从素材可知：推理阶段固定。") == "推理阶段固定。"
    assert clean_explanation("从素材中可以看出，推理阶段固定。") == "推理阶段固定。"
    assert clean_explanation("注意力机制通过 Query 加权。") == "注意力机制通过 Query 加权。"
    assert clean_explanation("根据材料力学公式计算。") == "根据材料力学公式计算。"
    assert clean_explanation(None) is None


def test_generation_prompt_forbids_source_like_explanation():
    messages = build_generation_messages(
        "indefinite",
        1,
        "【素材 0】标题\n内容",
        "practice",
        avoid_stems=["最近出过的旧题干"],
        focus="易混概念对比",
    )
    system = messages[0]["content"]
    user = messages[1]["content"]
    assert "素材指出" in system
    assert "不要提素材" in system
    assert "最近出过的旧题干" in user
    assert "易混概念对比" in user


def test_normalize_question_cleans_explanation_prefix():
    raw = {
        "question_type": "indefinite",
        "source_index": 0,
        "content": {"stem": "题干", "options": ["A", "B", "C", "D"]},
        "reference_answer": {"correct_options": [0, 2]},
        "explanation": "素材指出，注意力机制通过 Query 加权。",
    }
    normalized = normalize_question(raw, "indefinite", ITEMS)
    assert normalized is not None
    assert normalized["explanation"] == "注意力机制通过 Query 加权。"


def test_normalize_question_maps_source_index_and_validates_shape():
    raw = {
        "question_type": "indefinite",
        "source_index": 1,
        "content": {"stem": "题干", "options": ["A", "B", "C", "D"]},
        "reference_answer": {"correct_options": [2, 0]},
        "explanation": "解析",
    }
    normalized = normalize_question(raw, "indefinite", ITEMS)
    assert normalized is not None
    assert normalized["video_id"] == "v2"
    assert normalized["chapter_id"] == "c2"
    assert normalized["reference_answer"] == {"correct_options": [0, 2]}
    assert normalized["full_score"] == 10.0

    raw["content"]["options"] = ["A", "B", "C"]
    assert normalize_question(raw, "indefinite", ITEMS) is None


def test_normalize_questions_drops_invalid_and_duplicate_stems():
    raw_questions = [
        {
            "question_type": "essay",
            "content": {"stem": "同一题干"},
            "reference_answer": {"reference": "参考", "key_points": ["一", "二", "三"]},
            "explanation": "",
        },
        {
            "question_type": "essay",
            "content": {"stem": "同一题干"},
            "reference_answer": {"reference": "参考", "key_points": ["一", "二", "三"]},
            "explanation": "",
        },
        {
            "question_type": "essay",
            "content": {"stem": "要点不足"},
            "reference_answer": {"reference": "参考", "key_points": ["一"]},
            "explanation": "",
        },
    ]
    normalized = normalize_questions(raw_questions, "essay", ITEMS)
    assert len(normalized) == 1
    assert normalized[0]["content"]["stem"] == "同一题干"


def _fake_question(question_type, index=0):
    if question_type == "indefinite":
        content = {"stem": f"题目{index}", "options": ["A", "B", "C", "D"]}
        reference = {"correct_options": [0, 2]}
    elif question_type == "essay":
        content = {"stem": f"论述{index}"}
        reference = {"reference": "参考", "key_points": ["一", "二", "三"]}
    else:
        content = {"stem": f"场景{index}", "scenario": "角色、目标、约束"}
        reference = {"reference": "参考", "key_points": ["一", "二", "三"]}
    return {
        "question_type": question_type,
        "source_index": 1,
        "content": content,
        "reference_answer": reference,
        "explanation": "解析：说明该知识点的关键依据。",
    }


async def test_adapter_discards_failed_batch_and_records_shortfall(monkeypatch):
    async def fake_llm(messages, temperature=None, *, source=None):
        system = messages[0]["content"]
        if "【题型】indefinite" in system:
            return json.dumps({"questions": [_fake_question("indefinite")]}, ensure_ascii=False)
        return "不是 JSON"

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamPaperGeneratorAdapter()
    result = await adapter.generate(
        generate_request(
            {"indefinite": 1, "essay": 0, "code": 0, "scenario": 1, "total": 2}
        )
    )
    assert [question["question_type"] for question in result["questions"]] == ["indefinite"]
    assert "scenario_batch_failed: 0" in result["warnings"]
    assert "scenario_short: 0/1" in result["warnings"]


async def test_adapter_all_batches_failed_raises_upstream(monkeypatch):
    async def fake_llm(messages, temperature=None, *, source=None):
        raise RuntimeError("model down")

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamPaperGeneratorAdapter()
    with pytest.raises(UpstreamError):
        await adapter.generate(
            generate_request(
                {"indefinite": 1, "essay": 0, "code": 0, "scenario": 0, "total": 1}
            )
        )


async def test_adapter_caps_overgenerated_batch(monkeypatch):
    async def fake_llm(messages, temperature=None, *, source=None):
        system = messages[0]["content"]
        if "【题型】indefinite" in system:
            return json.dumps(
                {
                    "questions": [
                        _fake_question("indefinite", 0),
                        _fake_question("indefinite", 1),
                        _fake_question("indefinite", 2),
                    ]
                },
                ensure_ascii=False,
            )
        return json.dumps(
            {"questions": [_fake_question("scenario", 0)]}, ensure_ascii=False
        )

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamPaperGeneratorAdapter()
    result = await adapter.generate(
        generate_request(
            {"indefinite": 1, "essay": 0, "code": 0, "scenario": 0, "total": 1}
        )
    )
    assert len([q for q in result["questions"] if q["question_type"] == "indefinite"]) == 1


async def test_adapter_tops_up_short_batch(monkeypatch):
    indefinite_calls = 0

    async def fake_llm(messages, temperature=None, *, source=None):
        nonlocal indefinite_calls
        system = messages[0]["content"]
        if "【题型】indefinite" in system:
            indefinite_calls += 1
            # 第一次只返回 1 道（请求 2 道），补题时再返回 1 道。
            return json.dumps(
                {"questions": [_fake_question("indefinite", indefinite_calls)]},
                ensure_ascii=False,
            )
        return json.dumps(
            {"questions": [_fake_question("scenario", 0)]}, ensure_ascii=False
        )

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamPaperGeneratorAdapter()
    result = await adapter.generate(
        generate_request(
            {"indefinite": 2, "essay": 0, "code": 0, "scenario": 0, "total": 2}
        )
    )
    questions = [q for q in result["questions"] if q["question_type"] == "indefinite"]
    assert len(questions) == 2
    assert indefinite_calls == 2
    assert "indefinite_short: 1/2" not in result["warnings"]


async def test_adapter_prunes_batch_warning_after_top_up(monkeypatch):
    scenario_calls = 0

    async def fake_llm(messages, temperature=None, *, source=None):
        nonlocal scenario_calls
        scenario_calls += 1
        # 初始批次和它的一次重试都失败，补题时才恢复。
        if scenario_calls <= 2:
            return "不是 JSON"
        return json.dumps(
            {"questions": [_fake_question("scenario", 0)]}, ensure_ascii=False
        )

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamPaperGeneratorAdapter()
    result = await adapter.generate(
        generate_request(
            {"indefinite": 0, "essay": 0, "code": 0, "scenario": 1, "total": 1}
        )
    )
    assert len(result["questions"]) == 1
    assert result["warnings"] == []


async def test_adapter_builds_code_question_without_model(monkeypatch):
    code_block = "\n".join(
        [
            "```python",
            "def compute(values):",
            "    total = 0",
            "    count = 0",
            "    for value in values:",
            "        total = total + value",
            "        count = count + 1",
            "    average = total / count",
            "    weighted = average * 2",
            "    rounded = round(weighted)",
            "    result = rounded + 1",
            "    output = result * 2",
            "    print(output)",
            "    return output",
            "    scale = 2",
            "    offset = 1",
            "```",
        ]
    )
    calls = []

    async def fake_llm(messages, temperature=None, *, source=None):
        system = messages[0]["content"]
        calls.append(system)
        for question_type in ("indefinite", "essay", "scenario"):
            if f"【题型】{question_type}" in system:
                return json.dumps(
                    {"questions": [_fake_question(question_type)]}, ensure_ascii=False
                )
        raise AssertionError("code question must not call the model")

    monkeypatch.setattr(adapter_module, "ainvoke_llm", fake_llm)
    adapter = ExamPaperGeneratorAdapter()
    items = [
        {
            "video_id": "v1",
            "chapter_id": "c1",
            "title": "代码素材",
            "content": code_block,
            "summary": "",
            "duration_seconds": 1.0,
        }
    ]
    result = await adapter.generate(
        generate_request(
            {"indefinite": 1, "essay": 1, "code": 1, "scenario": 1, "total": 4},
            items=items,
        )
    )
    code_questions = [q for q in result["questions"] if q["question_type"] == "code"]
    assert len(code_questions) == 1
    assert code_questions[0]["content"]["blanks"] >= 1
    assert "code_skipped" not in " ".join(result["warnings"])
    assert len(calls) == 3


async def test_adapter_rejects_invalid_request():
    adapter = ExamPaperGeneratorAdapter()
    with pytest.raises(UpstreamError):
        await adapter.generate({"mode": "practice"})
