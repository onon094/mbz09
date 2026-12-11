"""出题提示词构造（纯函数）。

本文件属于 exam_paper_generation 的 domain 层，只负责把清洗后的素材拼成
``messages``（list[dict]）并给出题型约束；不调用模型、不做网络请求。
适配器负责分批、并发、重试与解析。

约定：生成提示词要求模型额外输出 ``source_index``，用于把题目溯源到素材条目；
生产者在返回前会删除该字段，对编排者保持 §6.2 契约不变。
"""

from typing import Any

# 题型中文名，仅用于提示词可读性。
TYPE_LABELS = {
    "indefinite": "不定项选择题",
    "essay": "论述题",
    "scenario": "场景分析题",
    "code": "代码填空题",
}
# 每题满分（附录 A.3），固定 10 分。
QUESTION_FULL_SCORE = 10.0
# 生成请求共用的系统约束。
_COMMON_RULES = (
    "1. 只输出 JSON 对象，不要输出 Markdown 代码围栏、前后解释或多余文字。\n"
    "2. 按语义纠正 OCR 错字与硬换行，不要照搬乱码；概念题忽略代码块内容。\n"
    f"3. 每道题的 full_score 固定为 {QUESTION_FULL_SCORE}，不要改写。\n"
    "4. 必须严格生成指定数量的题目，不能多也不能少；题目必须依据素材，"
    "不得编造素材之外的课程事实；explanation 直接解释知识点，"
    "不要出现“素材指出/根据素材/文中提到/材料显示”等引用来源的字样，"
    "也不要写“第几条素材”或素材编号。"
)


def build_source_context(items: list[dict[str, Any]], mode: str) -> str:
    """把素材条目拼成带编号的上下文，编号与 source_index 对应。

    参数:
        items: 生产者请求中的素材列表，顺序即编号。
        mode: practice 用正文，chapter_exam 优先用摘要。

    返回:
        str: 形如 ``【素材 0】标题\\n内容`` 的分节文本。
    """
    sections: list[str] = []
    for index, item in enumerate(items):
        title = str(item.get("title") or item.get("video_id") or f"素材{index}")
        if mode == "chapter_exam":
            body = str(item.get("summary") or "") or str(item.get("content") or "")[:800]
        else:
            body = str(item.get("content") or "") or str(item.get("summary") or "")
        sections.append(f"【素材 {index}】{title}\n{body}")
    return "\n\n".join(sections)


def build_generation_messages(
    question_type: str,
    count: int,
    context: str,
    mode: str,
    *,
    avoid_stems: list[str] | None = None,
    focus: str | None = None,
) -> list[dict[str, str]]:
    """构造某一题型的生成提示词。

    参数:
        question_type: indefinite / essay / scenario。
        count: 本批需要生成的题目数量，正整数。
        context: build_source_context 返回的带编号素材。
        mode: practice 或 chapter_exam。
        avoid_stems: 最近已经出过的题干，禁止重复或只换说法。
        focus: 本批建议的考查角度。

    返回:
        list[dict[str, str]]: 依次为 system 与 user 的消息列表。

    异常:
        ValueError: 题型不支持或数量非正。
    """
    if question_type not in {"indefinite", "essay", "scenario"}:
        raise ValueError(f"不支持的生成题型：{question_type}")
    if count <= 0:
        raise ValueError("count 必须为正整数")
    label = TYPE_LABELS[question_type]
    instructions = _type_instructions(question_type, count)
    system = (
        f"你是课程命题助手，负责生成{label}。\n"
        f"【题型】{question_type}\n"
        f"【模式】{mode}\n"
        f"{_COMMON_RULES}\n"
        f"{instructions}"
    )

    focus_line = f"【本批重点】{focus}\n" if focus else ""
    avoid_block = _build_avoid_block(avoid_stems)
    user = (
        f"请基于以下素材生成 {count} 道{label}。\n"
        f"题目数量：{count}\n"
        "source_index 取素材编号（从 0 开始），题目依据哪条素材就填哪个编号。\n"
        f"{focus_line}"
        f"{avoid_block}\n"
        f"{context}\n\n"
        "只输出如下 JSON：\n"
        '{"questions":[{"question_type":"' + question_type + '","source_index":0,'
        '"content":{...},"reference_answer":{...},"explanation":"解析"}]}'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _build_avoid_block(avoid_stems: list[str] | None) -> str:
    """把最近题干拼成“禁止复用”提示块。

    参数:
        avoid_stems: 最近出过的题干，最多取前 20 条。

    返回:
        str: 提示块；没有可避免的题干时返回空字符串。
    """
    if not avoid_stems:
        return ""

    lines = [
        "【最近已经出过的题干，必须更换考点和提问角度，禁止复用或只换说法】"
    ]
    for index, stem in enumerate(avoid_stems[:20], start=1):
        text = " ".join(str(stem).split())[:200]
        if text:
            lines.append(f"{index}. {text}")
    return "\n".join(lines) + "\n" if len(lines) > 1 else ""


def _type_instructions(question_type: str, count: int) -> str:
    """返回题型的字段与质量约束文本。

    参数:
        question_type: 题型枚举。
        count: 本批题量，用于提醒数量。

    返回:
        str: 追加到 system 的约束文本。
    """
    if question_type == "indefinite":
        return (
            f"5. 共生成 {count} 道，每题 content 为 {{\"stem\":str,\"options\":[四个字符串]}}；\n"
            "6. options 固定 4 个，干扰项基于常见误区；\n"
            "7. reference_answer 为 {\"correct_options\":[0-3 的不重复下标]}，至少 1 个正确项；\n"
            "8. explanation 用 1–3 句逐项说明正确项为什么对、错误项为什么错；"
            "直接陈述知识点，不要提素材。"
        )
    if question_type == "essay":
        return (
            f"5. 共生成 {count} 道，每题 content 为 {{\"stem\":str}}；\n"
            "6. reference_answer 为 {\"reference\":str,\"key_points\":[3–5 条评分要点]}；\n"
            "7. explanation 简述答题思路，中文 2–4 句；直接讲知识点，不要提素材。"
        )
    return (
        f"5. 共生成 {count} 道，每题 content 为 {{\"stem\":str,\"scenario\":str}}；\n"
        "6. scenario 必须包含角色、目标与约束；\n"
        "7. reference_answer 为 {\"reference\":str,\"key_points\":[3–5 条评分要点]}；\n"
        "8. explanation 简述分析框架，中文 2–4 句；直接讲知识点，不要提素材。"
    )
