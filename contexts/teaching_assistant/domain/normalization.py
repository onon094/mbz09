"""L0 精确缓存规范化、缓存 Key 构造与按需上下文改写判定。"""

import hashlib
import re
import unicodedata

_WHITESPACE_RE = re.compile(r"\s+")
_ANAPHORA_CUES = (
    "它",
    "它们",
    "这个",
    "那个",
    "这种",
    "那种",
    "这",
    "那",
    "上述",
    "上面",
    "前面",
    "刚才",
    "上一个",
    "上一节",
    "再举个例子",
    "展开说说",
    "详细说说",
    "为什么呢",
    "举个例子",
    "那如果",
)


def normalize_question_l0(question: str) -> str:
    """L0 规范化：全半角统一、去首尾空白、折叠连续空白；保留原标点以免误命中。"""
    normalized = unicodedata.normalize("NFKC", question)
    normalized = _WHITESPACE_RE.sub(" ", normalized).strip()
    return normalized


def build_l0_cache_key(
    *,
    course_id: str,
    kb_version: str,
    prompt_version: str,
    normalized_question: str,
) -> str:
    """按课程、知识库版本、提示词版本与规范化问题摘要生成隔离缓存键。"""
    digest = hashlib.sha256(normalized_question.encode("utf-8")).hexdigest()
    return f"teaching:l0:{course_id}:{kb_version}:{prompt_version}:{digest}"


def needs_context_rewrite(question: str, *, has_history: bool) -> bool:
    """判断问题是否含糊或依赖多轮上文；意思明确的问题直接进检索。"""
    if not has_history:
        return False
    cleaned = normalize_question_l0(question)
    if not cleaned:
        return False
    if any(cue in cleaned for cue in _ANAPHORA_CUES):
        return True
    # “RAG是什么”“Redis”等短问题本身已有明确主题，不能仅凭长度触发改写。
    return bool(re.fullmatch(
        r"(?:继续|还有吗|举例|为什么|怎么做|怎么写|再讲讲|具体呢|然后呢|有什么用|详细点|再说一遍)[?。!]*",
        cleaned,
    ))


# 明确的非教学请求在本地处理，混合问题保留技术语境（如“用 Python 查天气”）。
_TECH = re.compile(
    r"python|pytorch|redis|docker|git(?![a-z])|milvus|rag(?![a-z])|transformer|langchain|langgraph|"
    r"javascript|java|sql|vue|api(?![a-z])|llm|mcp|dify|agent|embedding|http|fastapi|"
    r"代码|算法|神经网络|深度学习|机器学习|注意力|数据库|向量|检索|编程|接口|函数|"
    r"模型|智能体|知识图谱|知识库|缓存|服务器|架构|数据结构|编译|报错|并行计算",
    re.I,
)


def question_route(question: str) -> str:
    """只对明确意图走快速路径，其他问题交给轻量的学习相关性判断。"""
    text = normalize_question_l0(question)
    if re.fullmatch(
        r"(?:老师|助教|同学)?(?:你好|您好|早上好|晚上好|早安|晚安|嗨|哈[喽啰]|在吗|"
        r"你是谁|你能做什么|谢谢你?|多谢|好的|再见|拜拜|hi|hello|thanks)(?:呀|啊|啦|吗|老师|助教)?[ ,.，。!?~]*",
        text, re.I,
    ):
        return "greeting"
    if re.search(r"退[款费]|开票|发票|转人工|联系客服|购买课程|报名费|怎么报名|课程价格|课程多少钱|课程优惠|开通会员", text):
        return "support"
    if _TECH.search(text):
        return "study"
    if re.search(
        r"天气|气温|吃什么|吃啥|讲.*笑话|写.*情书|陪我聊|股票|彩票|星座|几点了|今天几号|"
        r"旅游攻略|推荐.*电影|唱首歌|闲聊|weather|tell me a joke", text, re.I,
    ):
        return "other"
    if re.search(r"课件|知识点|本节|章节|原理|概念|推导|公式|复杂度|怎么实现|量子计算|量子纠缠", text):
        return "study"
    return "unknown"
