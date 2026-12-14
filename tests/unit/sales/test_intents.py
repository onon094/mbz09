"""测试：意图枚举与 normalize_intent。"""

from contexts.sales_assistant.domain.intents import Intent, normalize_intent


def test_normalize_known_intent():
    """正常意图能正确识别。"""
    assert normalize_intent("direction_guide") is Intent.DIRECTION_GUIDE
    assert normalize_intent("course_intro") is Intent.COURSE_INTRO
    assert normalize_intent("enrollment_faq") is Intent.ENROLLMENT_FAQ
    assert normalize_intent("study_faq") is Intent.STUDY_FAQ
    assert normalize_intent("lead_capture") is Intent.LEAD_CAPTURE


def test_normalize_ignores_space_and_case():
    """多余空格、大小写不一致也能识别。"""
    assert normalize_intent(" LEAD_CAPTURE ") is Intent.LEAD_CAPTURE
    assert normalize_intent("Study_Faq") is Intent.STUDY_FAQ


def test_normalize_unknown_returns_none():
    """不认识的字符串、空串、None 都返回 None。"""
    assert normalize_intent("不知道") is None
    assert normalize_intent("") is None
    assert normalize_intent(None) is None


def test_has_five_business_intents_plus_fallback():
    """需求里的 5 类业务意图 + 1 个内部 fallback（报告 P0-1）。"""
    values = {item.value for item in Intent}
    assert values == {
        "direction_guide",
        "course_intro",
        "enrollment_faq",
        "study_faq",
        "lead_capture",
        # 兜底：让模型拿不准时明确说「不确定」，而不是硬套前五类
        "fallback",
    }


def test_normalize_handles_spaces_and_hyphens():
    """LLM 输出带空格 / 连字符 / 大小写也能识别。"""
    assert normalize_intent("direction guide") is Intent.DIRECTION_GUIDE
    assert normalize_intent("Course-Intro") is Intent.COURSE_INTRO
    assert normalize_intent(" LEAD_CAPTURE ") is Intent.LEAD_CAPTURE
