"""后台题目只读展示文本测试（FR-027）。"""

from __future__ import annotations

from datetime import datetime, timezone

from contexts.admin_console.domain.models import QuestionSummary
from contexts.admin_console.interface.mappers import to_question_item
from contexts.admin_console.interface.question_display import (
    render_question_text,
    render_reference_answer_text,
)

NOW = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)


def test_indefinite_question_text_and_answer() -> None:
    content = {
        "stem": "下列关于注意力的说法，正确的是？",
        "options": ["只看 Q", "需要 Q/K/V", "位置编码无关", "可并行计算"],
    }
    reference = {"correct_options": [1, 3]}

    assert render_question_text("indefinite", content) == (
        "下列关于注意力的说法，正确的是？\n"
        "A. 只看 Q\n"
        "B. 需要 Q/K/V\n"
        "C. 位置编码无关\n"
        "D. 可并行计算"
    )
    assert render_reference_answer_text("indefinite", reference) == "B、D"


def test_code_question_text_and_blanks() -> None:
    content = {
        "stem": "阅读代码，补全空缺。",
        "code": "def add(a, b):\n    return ___(1)___",
    }
    reference = {"blanks": ["a + b"]}

    assert render_question_text("code", content) == (
        "阅读代码，补全空缺。\n\n【代码】\ndef add(a, b):\n    return ___(1)___"
    )
    assert render_reference_answer_text("code", reference) == "空1：a + b"


def test_scenario_question_text_and_reference_points() -> None:
    content = {"scenario": "线上延迟升高，请排查。", "stem": "给出改进方案。"}
    reference = {
        "reference": "先定位慢查询，再补充索引。",
        "key_points": ["观察监控", "定位瓶颈"],
    }

    assert render_question_text("scenario", content) == (
        "【场景】\n线上延迟升高，请排查。\n\n【题目】\n给出改进方案。"
    )
    assert render_reference_answer_text("scenario", reference) == (
        "先定位慢查询，再补充索引。\n\n评分要点：\n1. 观察监控\n2. 定位瓶颈"
    )


def test_essay_keeps_reference_and_points() -> None:
    reference = {"reference": "解释清楚即可。", "key_points": ["定义", "示例"]}

    assert render_question_text("essay", {"stem": "请说明原理。"}) == "请说明原理。"
    assert render_reference_answer_text("essay", reference) == (
        "解释清楚即可。\n\n评分要点：\n1. 定义\n2. 示例"
    )


def test_missing_fields_fall_back_to_json_or_dash() -> None:
    assert render_question_text("indefinite", None) == "—"
    assert render_reference_answer_text("essay", {}) == "—"
    assert '"correct_options"' in render_reference_answer_text(
        "indefinite", {"correct_options": "legacy"}
    )


def test_mapper_builds_readable_fields_and_keeps_raw_json() -> None:
    model = QuestionSummary(
        question_id="q1",
        practice_id="p1",
        video_id="v1",
        chapter_id="ch1",
        question_type="indefinite",
        status="active",
        full_score=5.0,
        created_at=NOW,
        sort_order=1,
        course_id="c1",
        course_title="Python 基础",
        student_id="s1",
        session_type="practice",
        submitted_at=NOW,
        content={"stem": "题干", "options": ["甲", "乙"]},
        reference_answer={"correct_options": [0]},
        explanation="解析",
    )

    out = to_question_item(model)

    assert out.question_text == "题干\nA. 甲\nB. 乙"
    assert out.reference_answer_text == "A"
    assert out.content["stem"] == "题干"
    assert out.course_title == "Python 基础"
    assert out.model_dump()["submitted_at"] == "2026-12-15T08:00:00Z"
