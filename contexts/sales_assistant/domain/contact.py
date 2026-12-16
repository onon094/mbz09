"""留资抽取与校验：从用户一句话里抠出手机号 / 微信（纯确定性代码，不用 AI）。

红线：手机号这类敏感信息不能进日志、不能返回明文（脱敏在留资落库 / 展示时处理）。
本文件是纯逻辑，不依赖数据库 / 网络。
"""

import re
from dataclasses import dataclass

# 手机号：独立的一串 11 位数字。
# (?<!\d) = 左边不是数字，(?!\d) = 右边不是数字，
# 这样就不会把身份证号 / 订单号中间的一段错当成手机号。
_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")

# 微信：独立的一段英文 / 数字（前后不能紧挨着字母或数字），共 6~20 位。
# 这个正则只用来“校验一个值是不是微信号”，不负责从一句话里找微信号。
_WECHAT_RE = re.compile(r"(?<![a-zA-Z0-9_-])[a-zA-Z][a-zA-Z0-9_-]{5,19}(?![a-zA-Z0-9_-])")

# 从一句话里找微信号的正则（修复“把英文单词误当成微信号”，并支持“微信号是/：”等常见写法）：
# 1. 必须出现「微信 / wechat / wx / vx」这类提示词；
# 2. 微信号要紧跟在提示词后面。中间允许的组合是：
#    可选的“号” + 可选的“是/叫/为” + 可选的“冒号/等号”，再隔可选空格；
#    这样「微信号是 x」「微信号：x」「我的微信号:x」「微信是 x」都能识别；
# 3. 后面不能立刻再跟字母/数字/汉字（例如「微信群」「微信答疑群」就不算留微信）。
_WECHAT_CONTEXT_RE = re.compile(
    r"(?:微信|wechat|wx|vx)\s*(?:号)?\s*(?:是|叫|为)?\s*[:：=]?\s*"
    r"([a-zA-Z][a-zA-Z0-9_-]{5,19})(?![a-zA-Z0-9_\-\u4e00-\u9fa5])",
    re.IGNORECASE,
)

# 这些词本身只是“微信提示词”，不是微信号，抽到的时候要排除掉。
_WECHAT_HINT_WORDS = {"wechat", "weixin", "wx", "vx"}

# 姓氏：“姓X”，X 是 1~2 个汉字（支持复姓如“欧阳”）。
# (?!名|氏) 排除“姓名 / 姓氏”这种词被误认成姓。
_SURNAME_RE = re.compile(r"姓(?!名|氏)([\u4e00-\u9fa5]{1,2})")


@dataclass(frozen=True)
class ContactInfo:
    """抽取到的联系方式。phone / wechat 至少一个有值；都没有说明没抽到。"""

    phone: str | None = None
    wechat: str | None = None

    @property
    def has_value(self) -> bool:
        """是否抽到了有效联系方式（手机号或微信）。"""
        return self.phone is not None or self.wechat is not None


def is_valid_phone(value: str) -> bool:
    """判断一个字符串整体是不是合法手机号。"""
    text = (value or "").strip()
    return bool(_PHONE_RE.fullmatch(text))


def is_valid_wechat(value: str) -> bool:
    """判断一个字符串整体是不是合法微信。"""
    text = (value or "").strip()
    return bool(_WECHAT_RE.fullmatch(text))


def extract_contact(text: str | None) -> ContactInfo:
    """从一句话里抽取手机号 / 微信。

    规则：
    1. 先找手机号（独立的 11 位数字）；
    2. 只有“微信提示词后面紧跟微信号”时才认微信号，避免把句子里别的英文单词当微信号；
    3. 都没有就返回空结果。
    这是确定性代码，结果稳定、可测试。
    """
    if not text:
        return ContactInfo()

    phone_match = _PHONE_RE.search(text)
    if phone_match:
        return ContactInfo(phone=phone_match.group(0))

    wechat_match = _WECHAT_CONTEXT_RE.search(text)
    if wechat_match:
        candidate = wechat_match.group(1)
        # 提示词本身（如 wechat）不算微信号
        if candidate.lower() not in _WECHAT_HINT_WORDS:
            return ContactInfo(wechat=candidate)

    return ContactInfo()


def mask_phones(text: str | None) -> str:
    """把文本里的手机号替换成脱敏形式（例如 138****5678）。

    用途（B-2）：最近对话 / 当前问题会作为上下文发给外部大模型，
    不能把用户留过的原手机号一起发出去；抽取（extract_contact）和落库仍用原文。
    """
    if not text:
        return ""

    def _replace(match: re.Match) -> str:
        phone = match.group(0)
        return phone[:3] + "****" + phone[-4:]

    return _PHONE_RE.sub(_replace, text)


def mask_wechat(text: str | None) -> str:
    """把文本里的“微信号”替换成脱敏形式（xiaoming6688 -> xia****6688）。

    只替换“微信提示词后面的微信号”，和 extract_contact 用同一套识别规则。
    """
    if not text:
        return ""

    def _replace(match: re.Match) -> str:
        value = match.group(1)
        if len(value) <= 6:
            return value  # 太短，遮不住，保持原样（几乎不会发生）
        masked = value[:3] + "****" + value[-4:]
        full = match.group(0)
        start = match.start(1) - match.start(0)
        end = match.end(1) - match.start(0)
        return full[:start] + masked + full[end:]

    return _WECHAT_CONTEXT_RE.sub(_replace, text)


def mask_contacts(text: str | None) -> str:
    """把文本里的手机号和微信号都脱敏（发给外部大模型前统一用这个）。"""
    return mask_wechat(mask_phones(text))


def extract_surname(text: str | None) -> str | None:
    """从一句话里抽“姓什么”，如“我姓张” -> 张；支持复姓如“欧阳”。"""
    if not text:
        return None
    match = _SURNAME_RE.search(text)
    return match.group(1) if match else None
