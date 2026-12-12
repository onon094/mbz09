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
_WECHAT_RE = re.compile(r"(?<![a-zA-Z0-9_-])[a-zA-Z][a-zA-Z0-9_-]{5,19}(?![a-zA-Z0-9_-])")

# 只有消息里出现这些"微信提示词"，才认为用户是在留微信，避免把普通英文单词当微信。
_WECHAT_HINT_RE = re.compile(r"微信|wechat|wx", re.IGNORECASE)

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
    2. 只有消息里出现"微信 / wechat / wx"时才找微信，否则不当成微信；
    3. 都没有就返回空结果。
    这是确定性代码，结果稳定、可测试。
    """
    if not text:
        return ContactInfo()

    phone_match = _PHONE_RE.search(text)
    if phone_match:
        return ContactInfo(phone=phone_match.group(0))

    if _WECHAT_HINT_RE.search(text):
        wechat_match = _WECHAT_RE.search(text)
        if wechat_match:
            return ContactInfo(wechat=wechat_match.group(0))

    return ContactInfo()


def extract_surname(text: str | None) -> str | None:
    """从一句话里抽“姓什么”，如“我姓张” -> 张；支持复姓如“欧阳”。"""
    if not text:
        return None
    match = _SURNAME_RE.search(text)
    return match.group(1) if match else None
