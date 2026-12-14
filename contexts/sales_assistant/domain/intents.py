"""意图（Intent）：把用户的一句话归到 6 类之一。

意图是后续“分流处理”的开关——判断这句话该走方向引导、课程推荐、FAQ 还是留资。
本文件是纯逻辑，不依赖数据库 / 网络 / LLM。

第 6 类 `fallback` 是**内部兜底**：让模型在拿不准时明确说「我不确定」，
而不是被逼着从 5 个选项里硬挑一个（实测「你好」「我不想学了」被硬判成留资）。
它不会新增前端可点选项，前端只在 `intent` 字段里看到多一个值。
"""

import re
from enum import Enum


class Intent(Enum):
    """销售助手认识的 6 种用户意图（5 个业务意图 + 1 个兜底）。"""

    DIRECTION_GUIDE = "direction_guide"  # 方向引导：想学编程、学什么好
    COURSE_INTRO = "course_intro"        # 课程介绍：有什么课
    ENROLLMENT_FAQ = "enrollment_faq"    # 报名 FAQ：学费 / 报名流程 / 包就业
    STUDY_FAQ = "study_faq"              # 学习 FAQ：学习周期 / 零基础
    LEAD_CAPTURE = "lead_capture"        # 留资：留下手机号 / 微信
    FALLBACK = "fallback"                # 兜底：问候、闲聊、抱怨、与业务无关


def normalize_intent(value: str | None) -> Intent | None:
    """把一段文字（通常是 LLM 输出）规范成 Intent。

    参数：
        value: 意图字符串，可能带多余空格、大小写不一致。
    返回：
        匹配到的 Intent；不认识就返回 None（上层据此走兜底处理）。
    """
    # 只保留字母和数字，忽略大小写、空格、下划线、连字符的差异，
    # 这样 LLM 写成 "direction guide" / "Direction-Guide" 也能匹配上。
    text = re.sub(r"[^a-z0-9]", "", (value or "").lower())
    for intent in Intent:
        if re.sub(r"[^a-z0-9]", "", intent.value) == text:
            return intent
    return None
