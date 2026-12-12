from contexts.teaching_assistant.domain.normalization import (
    build_l0_cache_key,
    needs_context_rewrite,
    normalize_question_l0,
)


def test_l0_normalization_handles_whitespace_and_width_without_collapsing_punctuation():
    base = normalize_question_l0("Transformer 是什么？")
    assert base == "Transformer 是什么?"
    assert normalize_question_l0("  Transformer   是什么？ ") == base
    assert normalize_question_l0("Ｔｒａｎｓｆｏｒｍｅｒ\u3000是什么?") == base
    # 缺少标点或换种问法在 L0 精确缓存中不强行合并
    assert normalize_question_l0("Transformer 是什么") != base
    assert normalize_question_l0("什么叫 Transformer？") != base


def test_l0_cache_key_isolates_course_kb_and_prompt_version():
    q = normalize_question_l0("Transformer 是什么？")
    k1 = build_l0_cache_key(course_id="c1", kb_version="v1", prompt_version="p1", normalized_question=q)
    k2 = build_l0_cache_key(course_id="c2", kb_version="v1", prompt_version="p1", normalized_question=q)
    k3 = build_l0_cache_key(course_id="c1", kb_version="v2", prompt_version="p1", normalized_question=q)
    k4 = build_l0_cache_key(course_id="c1", kb_version="v1", prompt_version="p2", normalized_question=q)
    assert len({k1, k2, k3, k4}) == 4
    assert k1.startswith("teaching:l0:c1:v1:p1:")


def test_needs_context_rewrite_only_for_ambiguous_followups():
    assert needs_context_rewrite("那它呢？", has_history=False) is False
    assert needs_context_rewrite("Transformer 是什么？", has_history=True) is False
    assert needs_context_rewrite("那它的复杂度呢？", has_history=True) is True
    assert needs_context_rewrite("举个例子", has_history=True) is True
