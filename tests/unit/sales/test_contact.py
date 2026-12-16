"""测试：留资抽取与校验（手机号 / 微信正则）。"""

from contexts.sales_assistant.domain.contact import (
    extract_contact,
    extract_surname,
    is_valid_phone,
    is_valid_wechat,
    mask_contacts,
)


def test_extract_phone_from_message():
    """一句话里有手机号时，能抠出来。"""
    info = extract_contact("我的手机号是 13812345678")
    assert info.phone == "13812345678"
    assert info.has_value


def test_extract_wechat_from_message():
    """一句话里有微信时，能抠出来。"""
    info = extract_contact("加我微信 zhangsan2024")
    assert info.wechat == "zhangsan2024"
    assert info.has_value


def test_extract_nothing_when_no_contact():
    """没有联系方式时，返回空结果。"""
    info = extract_contact("我想学编程")
    assert not info.has_value
    assert info.phone is None
    assert info.wechat is None


def test_extract_empty_or_none():
    """空串 / None 都返回空结果，不报错。"""
    assert not extract_contact("").has_value
    assert not extract_contact(None).has_value


def test_is_valid_phone():
    """手机号校验：合法 / 非法。"""
    assert is_valid_phone("13812345678")
    assert not is_valid_phone("12345")
    assert not is_valid_phone("23812345678")  # 第二位不是 3~9


def test_is_valid_wechat():
    """微信校验：合法 / 非法。"""
    assert is_valid_wechat("zhangsan")
    assert not is_valid_wechat("123456")  # 数字开头不合法
    assert not is_valid_wechat("ab")      # 太短


def test_phone_not_extracted_from_long_number():
    """身份证/订单号这种长数字，中间的一段不会被当成手机号。"""
    assert not extract_contact("我的身份证110101199001011234").has_value


def test_wechat_needs_hint():
    """只有提到“微信”才提取微信；否则英文串不当成微信。"""
    assert not extract_contact("我的账号是 abcdefg").has_value
    assert extract_contact("加我微信 abcdefg").wechat == "abcdefg"


def test_extract_surname():
    """能从“姓X”里抽出姓氏，支持复姓。"""
    assert extract_surname("我姓张") == "张"
    assert extract_surname("姓欧阳，手机号13812345678") == "欧阳"
    assert extract_surname("我想学编程") is None


def test_extract_surname_ignores_name_label():
    """“姓名”这种词不会被误认成姓氏。"""
    assert extract_surname("姓名") is None
    assert extract_surname("请填写姓名和联系方式") is None


# ---------- 第四轮整改：微信号必须紧跟提示词才抽，微信号也要脱敏 ----------


def test_wechat_only_extracted_when_it_follows_hint():
    """报告第 1 条的三句反例：英文单词不该被当成微信号。"""
    assert extract_contact("学 JavaScript 有微信答疑群吗").wechat is None
    assert extract_contact("学Python有微信群吗").wechat is None
    assert extract_contact("有wechat群吗，我想学人工智能").wechat is None


def test_wechat_extracted_after_explicit_hint():
    """微信提示词后面紧跟微信号时，能正确抽出。"""
    assert extract_contact("我微信是 xiaoming6688").wechat == "xiaoming6688"
    assert extract_contact("微信号 abcdef123").wechat == "abcdef123"
    assert extract_contact("微信：zhangsan2024").wechat == "zhangsan2024"


def test_wechat_extracted_for_common_connector_combos():
    """N5-1：微信号是/：这类“号+是/冒号”的常见写法也要能识别。"""
    assert extract_contact("微信号是xiaoming6688").wechat == "xiaoming6688"
    assert extract_contact("微信号：xiaoming6688").wechat == "xiaoming6688"
    assert extract_contact("我的微信号:xiaoming6688").wechat == "xiaoming6688"


def test_phone_still_has_priority():
    """一句话里同时有手机号和微信号时，优先取手机号（原来的规则不变）。"""
    contact = extract_contact("我电话 13812345678，微信 xiaoming6688")
    assert contact.phone == "13812345678"
    assert contact.wechat is None


def test_mask_contacts_masks_phone_and_wechat():
    """发给大模型前，手机号和微信号都要脱敏。"""
    masked = mask_contacts("我手机号 13812345678，微信是 xiaoming6688")
    assert "13812345678" not in masked
    assert "138****5678" in masked
    assert "xiaoming6688" not in masked
    assert "xia****6688" in masked
