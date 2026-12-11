"""测试：SalesService 用例编排（注入假 LLM + 假端口，不碰真实 LLM / DB / 网络）。"""

import pytest

from contexts.sales_assistant.application.service import SalesService
from contexts.sales_assistant.domain.ports import Category, Course, FaqEntry

# ---------- 假实现（测试替身） ----------

class FakeLLM:
    """假 LLM：按“意图识别 / 生成话术”返回预设内容，不发真实请求。"""

    def __init__(self, classify, reply="这是测试回复"):
        self._classify = classify  # classify(message) -> 意图字符串
        self.reply = reply

    async def __call__(self, messages, temperature=None):
        system = messages[0]["content"] if messages else ""
        if "意图识别" in system:
            user_message = messages[-1]["content"]
            return self._classify(user_message)
        return self.reply


class RaisingLLM:
    """总是失败的假 LLM：用来测“LLM 挂了走降级”。"""

    async def __call__(self, messages, temperature=None):
        raise RuntimeError("llm down")


class FakeCourseCatalog:
    """假课程目录：返回写死的分类与课程数据。"""

    def __init__(self):
        self.level1 = [Category(id="be", name="后端开发")]
        self.level2_map = {"be": [Category(id="be_java", name="Java 后端工程师")]}
        self.courses_map = {"be_java": [Course(name="Java 后端工程师", intro="Java 全栈课程")]}

    async def get_level1(self):
        return list(self.level1)

    async def get_level2(self, parent_id):
        return list(self.level2_map.get(parent_id, []))

    async def get_courses(self, level2_id):
        return list(self.courses_map.get(level2_id, []))


class FakeFaqRetriever:
    """假 FAQ 检索：返回预设的条目。"""

    def __init__(self, entries=None):
        self.entries = entries or []

    def search(self, question, top_k=3):
        return list(self.entries[:top_k])


class FakeVipReport:
    """假 VIP 上报：只把上报的线索记下来，不真发请求。"""

    def __init__(self):
        self.reported = []

    async def report(self, lead):
        self.reported.append(lead)


class FakeLeadRepository:
    """假线索仓储：把保存的线索记在内存里。"""

    def __init__(self):
        self.saved = []

    async def save(self, lead):
        self.saved.append(lead)
        return "lead-1"


class FakeConversationRepository:
    """假会话仓储：把消息记在内存里，方便断言。"""

    def __init__(self):
        self.messages = []
        self.history = []  # 预置的历史用户消息（测“状态恢复”用）

    async def append_message(self, *, role, message, conversation_id):
        self.messages.append({"role": role, "message": message, "conversation_id": conversation_id})

    async def list_user_messages(self, conversation_id):
        return list(self.history)


class FakeStateStore:
    """假状态存取：用普通 dict 模拟缓存。"""

    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ttl=None):
        self.data[key] = value


@pytest.fixture
def fakes():
    """把所有假实现打包，方便每个测试注入。"""
    return {
        "course": FakeCourseCatalog(),
        "faq": FakeFaqRetriever(),
        "vip": FakeVipReport(),
        "lead": FakeLeadRepository(),
        "conversation": FakeConversationRepository(),
        "state": FakeStateStore(),
    }


def build_service(fakes, classify=None, reply="这是测试回复"):
    """用假实现组装一个 SalesService。classify 默认把一切都判成方向引导。"""
    classify = classify or (lambda message: "direction_guide")
    return SalesService(
        llm=FakeLLM(classify=classify, reply=reply),
        course_catalog=fakes["course"],
        faq_retriever=fakes["faq"],
        vip_report=fakes["vip"],
        lead_repository=fakes["lead"],
        conversation_repository=fakes["conversation"],
        state_store=fakes["state"],
    )


# ---------- 测试 ----------

async def test_direction_guide_vague_shows_level1(fakes):
    """模糊提问 -> 展示一级方向选项。"""
    service = build_service(fakes)
    reply = await service.chat("我想学编程", "conv-1")
    assert reply.intent == "direction_guide"
    assert reply.options == [{"id": "be", "name": "后端开发"}]
    assert reply.state["level1_id"] is None


async def test_direction_guide_select_level1(fakes):
    """用户选一级方向 -> 状态更新，下一步展示二级岗位。"""
    service = build_service(fakes)
    reply = await service.chat("后端开发", "conv-1")
    assert reply.state["level1_id"] == "be"
    assert reply.options == [{"id": "be_java", "name": "Java 后端工程师"}]


async def test_course_intro_with_courses(fakes):
    """选到二级岗位后问课程 -> 返回课程列表 + LLM 话术。"""
    service = build_service(fakes, classify=lambda m: "course_intro", reply="后端方向有这些课程")
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})
    reply = await service.chat("有什么课", "conv-1")
    assert reply.intent == "course_intro"
    assert reply.courses[0]["name"] == "Java 后端工程师"
    assert reply.reply.startswith("后端方向有这些课程")


async def test_course_intro_no_courses_tells_truth(fakes):
    """无匹配课程 -> 如实告知并引导留资（不编造）。"""
    fakes["course"].courses_map = {}
    service = build_service(fakes, classify=lambda m: "course_intro")
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})
    reply = await service.chat("有什么课", "conv-1")
    assert reply.courses == []
    assert "没有匹配" in reply.reply


async def test_course_intro_without_level2_guides(fakes):
    """还没选到二级岗位就问课程 -> 先引导选方向，并给出方向选项。"""
    service = build_service(fakes, classify=lambda m: "course_intro")
    reply = await service.chat("有什么课", "conv-1")
    assert reply.courses == []
    assert "方向" in reply.reply
    assert reply.options == [{"id": "be", "name": "后端开发"}]


async def test_faq_hit(fakes):
    """FAQ 命中 -> LLM 基于命中条目回答。"""
    fakes["faq"].entries = [FaqEntry(question="学费多少钱？", answer="标准学费 12800 元", score=0.9)]
    service = build_service(fakes, classify=lambda m: "enrollment_faq", reply="标准学费 12800 元")
    reply = await service.chat("学费多少钱", "conv-1")
    assert reply.intent == "enrollment_faq"
    assert reply.reply.startswith("标准学费 12800 元")


async def test_faq_miss_falls_back(fakes):
    """FAQ 未命中 -> 走兜底话术，不编造。"""
    service = build_service(fakes, classify=lambda m: "study_faq")
    reply = await service.chat("一个很奇怪的问题", "conv-1")
    assert reply.intent == "study_faq"
    assert "联系老师" in reply.reply


async def test_lead_capture_valid(fakes):
    """留手机号 -> 落库 + 上报 + 脱敏回显。"""
    service = build_service(fakes, classify=lambda m: "lead_capture")
    reply = await service.chat("我手机号 13812345678", "conv-1")
    assert reply.lead_saved is True
    assert reply.contact_masked == "138****5678"
    assert len(fakes["lead"].saved) == 1
    assert len(fakes["vip"].reported) == 1


async def test_lead_capture_invalid(fakes):
    """没留有效联系方式 -> 追问，不落库。"""
    service = build_service(fakes, classify=lambda m: "lead_capture")
    reply = await service.chat("我想了解一下", "conv-1")
    assert reply.lead_saved is False
    assert fakes["lead"].saved == []


async def test_unknown_intent_falls_back(fakes):
    """LLM 识别不出意图 -> 走兜底话术。"""
    service = build_service(fakes, classify=lambda m: "乱写的意图")
    reply = await service.chat("随便说点什么", "conv-1")
    assert "联系老师" in reply.reply


async def test_conversation_records_two_messages(fakes):
    """每轮问答落 user + assistant 两条记录，共用一个 conversation_id。"""
    service = build_service(fakes)
    await service.chat("我想学编程", "conv-1")
    messages = fakes["conversation"].messages
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert all(m["conversation_id"] == "conv-1" for m in messages)


async def test_llm_failure_returns_degraded_reply(fakes):
    """LLM 挂了 -> 重试后仍失败 -> 返回降级话术，会话仍落两条记录。"""
    service = build_service(fakes)
    service.llm = RaisingLLM()  # 换成总是失败的 LLM
    reply = await service.chat("我想学编程", "conv-1")
    assert "网络繁忙" in reply.reply
    assert [m["role"] for m in fakes["conversation"].messages] == ["user", "assistant"]


async def test_reply_has_follow_up_suffix(fakes):
    """普通回复末尾带“引导留资”的话（换行显示）。"""
    service = build_service(fakes)
    reply = await service.chat("我想学编程", "conv-1")
    assert reply.reply.endswith("如果想要深入了解课程，请留下联系方式")
    assert "\n如果想要深入了解课程，请留下联系方式" in reply.reply


async def test_lead_capture_reply_has_no_suffix(fakes):
    """留资成功的回复末尾不再重复加“请留下联系方式”。"""
    service = build_service(fakes, classify=lambda m: "lead_capture")
    reply = await service.chat("我手机号 13812345678", "conv-1")
    assert reply.lead_saved is True
    assert "如果想要深入了解课程，请留下联系方式" not in reply.reply


async def test_state_recovers_from_history_after_cache_loss(fakes):
    """缓存里没状态时，能从历史消息回忆出用户选过的方向。"""
    # 历史里有“后端开发”和“Java 后端工程师”，但状态缓存是空的
    fakes["conversation"].history = ["后端开发", "Java 后端工程师"]
    service = build_service(fakes, classify=lambda m: "course_intro")

    reply = await service.chat("有什么课", "conv-1")

    assert reply.intent == "course_intro"
    assert reply.state == {"level1_id": "be", "level2_id": "be_java"}


async def test_course_intro_no_courses_returns_form(fakes):
    """无匹配课程引导留资时，回复里带留资表单。"""
    fakes["course"].courses_map = {}
    service = build_service(fakes, classify=lambda m: "course_intro")
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})

    reply = await service.chat("有什么课", "conv-1")

    assert reply.form is not None
    assert reply.form["action"] == "lead_capture"
    assert [field["name"] for field in reply.form["fields"]] == ["surname", "contact"]


async def test_lead_capture_stores_surname(fakes):
    """留资时“姓X”会被存进线索。"""
    service = build_service(fakes, classify=lambda m: "lead_capture")

    reply = await service.chat("我姓张，手机号13812345678", "conv-1")

    assert reply.lead_saved is True
    assert fakes["lead"].saved[0].name == "张"


async def test_switch_direction(fakes):
    """选了一级方向后，说另一个方向名能切换过去。"""
    fakes["course"].level1 = [Category(id="be", name="后端开发"), Category(id="fe", name="前端开发")]
    fakes["course"].level2_map = {
        "be": [Category(id="be_java", name="Java 后端工程师")],
        "fe": [Category(id="fe_web", name="Web 前端工程师")],
    }
    service = build_service(fakes)

    await service.chat("后端开发", "conv-1")
    reply = await service.chat("前端开发", "conv-1")

    assert reply.state["level1_id"] == "fe"
    assert reply.state["level2_id"] is None
    assert reply.options == [{"id": "fe_web", "name": "Web 前端工程师"}]


async def test_negation_not_treated_as_selection(fakes):
    """带否定词的话不会被当成“选择方向”。"""
    service = build_service(fakes)
    reply = await service.chat("我不想要后端开发", "conv-1")
    assert reply.state["level1_id"] is None
    assert reply.options == [{"id": "be", "name": "后端开发"}]


async def test_lead_form_reply_has_no_suffix(fakes):
    """带留资表单的引导回复，末尾不再重复加“请留下联系方式”。"""
    fakes["course"].courses_map = {}
    service = build_service(fakes, classify=lambda m: "course_intro")
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})

    reply = await service.chat("有什么课", "conv-1")

    assert reply.form is not None
    assert "如果想要深入了解课程，请留下联系方式" not in reply.reply
