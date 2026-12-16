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

    async def __call__(self, messages, temperature=None, *, source=None):
        system = messages[0]["content"] if messages else ""
        if "意图识别" in system:
            user_message = messages[-1]["content"]
            return self._classify(user_message)
        return self.reply


class RaisingLLM:
    """总是失败的假 LLM：用来测“LLM 挂了走降级”。"""

    async def __call__(self, messages, temperature=None, *, source=None):
        raise RuntimeError("llm down")


class IntentOnlyLLM:
    """意图识别正常，生成话术时失败：用来测“生成阶段 LLM 挂了”的兜底。"""

    def __init__(self, intent):
        self.intent = intent

    async def __call__(self, messages, temperature=None, *, source=None):
        system = messages[0]["content"] if messages else ""
        if "意图识别" in system:
            return self.intent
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

    async def get_courses(self, level2_id=None, level1_id=None):
        # 测试用假实现：只按二级岗位返回课程；level1_id 不参与筛选
        return list(self.courses_map.get(level2_id, []))


class FakeFaqRetriever:
    """假 FAQ 检索：返回预设的条目（端口已改为异步）。"""

    def __init__(self, entries=None):
        self.entries = entries or []

    async def search(self, question, top_k=3):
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

    async def exists(self, conversation_id, contact):
        """A-2：用“已保存的线索”模拟数据库去重。"""
        return any(
            getattr(lead, "conversation_id", None) == conversation_id and lead.contact == contact
            for lead in self.saved
        )


class FakeConversationRepository:
    """假会话仓储：把消息记在内存里，方便断言。"""

    def __init__(self):
        self.messages = []
        self.history = []  # 预置的历史用户消息（测“状态恢复”用）

    async def append_message(self, *, role, message, conversation_id, source_refs=None):
        self.messages.append(
            {
                "role": role,
                "message": message,
                "conversation_id": conversation_id,
                "source_refs": source_refs,
            }
        )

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


async def test_direction_guide_select_level2_recommends_courses(fakes):
    """ZG-05 方案 B：选完二级岗位后直接返回课程推荐，不再让用户多问一句。"""
    service = build_service(fakes, reply="后端方向有这些课程")
    await service.chat("后端开发", "conv-1")  # 先选一级
    reply = await service.chat("Java 后端工程师", "conv-1")  # 再选二级

    assert reply.intent == "course_intro"
    assert "已选" in reply.reply
    assert reply.courses
    assert reply.courses[0]["name"] == "Java 后端工程师"
    assert "后端方向有这些课程" in reply.reply


async def test_direction_guide_select_level2_no_courses_tells_truth(fakes):
    """选完二级但该岗位没课程：如实告知并引导留资，不编造。"""
    fakes["course"].courses_map = {}
    service = build_service(fakes)
    await service.chat("后端开发", "conv-1")  # 先选一级
    reply = await service.chat("Java 后端工程师", "conv-1")  # 再选二级

    assert reply.courses == []
    assert "没有匹配" in reply.reply
    assert reply.form is not None


async def test_context_source_refs_recorded_on_messages(fakes):
    """FR-006：会话消息的 source_refs 带上当时的意向方向/岗位上下文。"""
    service = build_service(fakes)

    # 第 1 轮：用户选一级方向。用户消息带“选之前”的上下文（还没选 -> None）；
    # AI 回答带“选之后”的上下文（level1_id=be）。
    await service.chat("后端开发", "conv-1")
    messages = fakes["conversation"].messages
    assert messages[0]["source_refs"] is None
    assert messages[1]["source_refs"] == [{"type": "sales_intent_context", "level1_id": "be"}]

    # 第 2 轮：用户选二级岗位。用户消息带上一轮的 level1；AI 回答带 level1 + level2。
    await service.chat("Java 后端工程师", "conv-1")
    messages = fakes["conversation"].messages
    assert messages[2]["source_refs"] == [{"type": "sales_intent_context", "level1_id": "be"}]
    assert messages[3]["source_refs"] == [
        {"type": "sales_intent_context", "level1_id": "be", "level2_id": "be_java"}
    ]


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
    """LLM 识别不出意图 -> 走兜底话术，引导回咨询 + 留资。"""
    service = build_service(fakes, classify=lambda m: "乱写的意图")
    reply = await service.chat("随便说点什么", "conv-1")
    assert "招生老师" in reply.reply
    assert "联系方式" in reply.reply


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


async def test_reply_with_contact_cta_not_duplicated(fakes):
    """回复里已经说过“留下联系方式”时，不再追加标准引导语（避免两句重复）。"""
    fakes["faq"].entries = [FaqEntry(question="学费多少钱？", answer="标准学费 12800 元", score=0.9)]
    service = build_service(
        fakes,
        classify=lambda m: "enrollment_faq",
        reply="详细情况可以留下联系方式，招生老师会尽快联系你～",
    )
    reply = await service.chat("学费多少钱", "conv-1")

    # 大模型已经说了一次“留下联系方式”，系统不应再追加第二句
    assert reply.reply.count("留下联系方式") == 1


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


class RaisingLeadRepository:
    """会抛异常的假线索仓储，测“落库失败给友好提示”。"""

    def __init__(self):
        self.calls = 0

    async def save(self, lead):
        self.calls += 1
        raise RuntimeError("db down")


async def test_lead_capture_save_failure_returns_friendly_reply(fakes):
    """线索落库失败时，返回友好提示，不崩溃（会话不阻塞）。"""
    fakes["lead"] = RaisingLeadRepository()
    service = build_service(fakes, classify=lambda m: "lead_capture")

    reply = await service.chat("我手机号 13812345678", "conv-1")

    assert reply.lead_saved is False
    assert "保存失败" in reply.reply
    assert reply.form is not None


async def test_switch_direction_after_both_selected(fakes):
    """一级、二级都选完后，仍能换方向或换岗位（Bug 2）。"""
    fakes["course"].level1 = [
        Category(id="be", name="后端开发"),
        Category(id="fe", name="前端开发"),
    ]
    fakes["course"].level2_map = {
        "be": [
            Category(id="be_java", name="Java 后端工程师"),
            Category(id="be_javaee", name="JavaEE"),
        ],
        "fe": [Category(id="fe_web", name="Web 前端工程师")],
    }
    service = build_service(fakes)

    # 先选完一级 + 二级
    await service.chat("后端开发", "conv-1")
    await service.chat("Java 后端工程师", "conv-1")

    # 换一级方向
    reply = await service.chat("前端开发", "conv-1")
    assert reply.state["level1_id"] == "fe"
    assert reply.state["level2_id"] is None

    # 换回后端，再换岗位（同一方向）
    await service.chat("后端开发", "conv-1")
    reply = await service.chat("JavaEE", "conv-1")
    assert reply.state["level1_id"] == "be"
    assert reply.state["level2_id"] == "be_javaee"


async def test_special_bie_not_false_positive(fakes):
    """"特别"里的"别"不是否定词，方向应正常选中（Bug 3）。"""
    service = build_service(fakes)
    reply = await service.chat("我特别想学后端开发", "conv-1")
    assert reply.state["level1_id"] == "be"


async def test_match_category_case_insensitive(fakes):
    """分类名大小写不一致也能匹配，如 JavaScript vs javascript（Bug 6）。"""
    fakes["course"].level2_map = {"be": [Category(id="be_js", name="JavaScript")]}
    service = build_service(fakes)
    await service.chat("后端开发", "conv-1")
    reply = await service.chat("javascript", "conv-1")
    assert reply.state["level2_id"] == "be_js"


async def test_contact_saved_when_intent_is_not_lead_capture(fakes):
    """主要意图不是留资时，话里带的手机号也要入库（Bug 7）。"""
    service = build_service(fakes, classify=lambda m: "direction_guide")
    reply = await service.chat("我想学后端开发，我电话13812345678", "conv-1")
    assert reply.lead_saved is True
    assert len(fakes["lead"].saved) == 1


class RaisingVipReport:
    """会抛异常的假 VIP 上报，测“上报失败不算保存失败”。"""

    async def report(self, lead):
        raise RuntimeError("vip down")


async def test_vip_failure_still_counts_saved_and_no_duplicate(fakes):
    """VIP 上报失败时线索已入库，按成功回复，且不重复入库（Bug 8）。"""
    fakes["vip"] = RaisingVipReport()
    service = build_service(fakes, classify=lambda m: "lead_capture")

    reply = await service.chat("我手机号 13812345678", "conv-1")
    assert reply.lead_saved is True
    assert "保存失败" not in reply.reply
    assert len(fakes["lead"].saved) == 1

    # 再发一次同样的手机号 -> 去重，不再入库
    await service.chat("我手机号 13812345678", "conv-1")
    assert len(fakes["lead"].saved) == 1


async def test_recover_state_skips_questions(fakes):
    """恢复状态时，疑问句不会被当成已选方向（Bug 5）。"""
    fakes["conversation"].history = ["后端开发好学吗？"]
    service = build_service(fakes, classify=lambda m: "course_intro")

    reply = await service.chat("有什么课", "conv-1")

    assert reply.state["level1_id"] is None


class BlankReplyLLM:
    """意图识别正常，但生成回复时返回空白（只有空格）。"""

    async def __call__(self, messages, temperature=None, *, source=None):
        system = messages[0]["content"] if messages else ""
        if "意图识别" in system:
            return "course_intro"
        return "   "


async def test_blank_reply_uses_fallback(fakes):
    """LLM 生成回复为空白时，用课程名兜底，不返回空（Bug 9）。"""
    service = build_service(fakes, classify=lambda m: "course_intro")
    service.llm = BlankReplyLLM()
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})

    reply = await service.chat("有什么课", "conv-1")

    assert reply.reply.strip()
    assert "Java 后端工程师" in reply.reply  # 课程名兜底


class CapturingLLM:
    """记录“生成话术”时收到的提示词，方便断言简介有没有传给大模型。"""

    def __init__(self, classify):
        self._classify = classify
        self.last_user_content = None

    async def __call__(self, messages, temperature=None, *, source=None):
        system = messages[0]["content"] if messages else ""
        if "意图识别" in system:
            return self._classify(messages[-1]["content"])
        self.last_user_content = messages[-1]["content"]
        return "这是推荐话术"


async def test_course_pitch_includes_intro(fakes):
    """课程推荐话术会把课程简介交给大模型（Bug 10）。"""
    service = build_service(fakes, classify=lambda m: "course_intro")
    service.llm = CapturingLLM(classify=lambda m: "course_intro")
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})

    await service.chat("有什么课", "conv-1")

    # 课程 intro 是 "Java 全栈课程"，应该出现在交给大模型的提示词里
    assert service.llm.last_user_content is not None
    assert "Java 全栈课程" in service.llm.last_user_content


# ---------- FAQ 兜底（带护栏）测试 ----------


def _faq(question, answer, score):
    """造一条带分数的 FAQ（方便控制“像不像”）。"""
    return FaqEntry(question=question, answer=answer, score=score)


async def test_faq_fallback_answers_when_fallback_intent(fakes):
    """fallback 意图，但 FAQ 高置信命中 -> 用 FAQ 回答，而不是“没把握回答”。"""
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("学费是多少？", "标准学费 12800 元。", 0.9)]
    )
    service = build_service(fakes, classify=lambda m: "fallback", reply="")
    reply = await service.chat("学费多少钱", "conv-1")
    assert "12800" in reply.reply


async def test_faq_fallback_answers_when_intent_none(fakes):
    """识别不出意图（None）时，FAQ 高置信命中 -> 也能用 FAQ 回答。"""
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("老师几点在线？", "老师早 9 点到晚 11 点在线。", 0.9)]
    )
    service = build_service(fakes, classify=lambda m: None, reply="")
    reply = await service.chat("老师几点上班", "conv-1")
    assert "在线" in reply.reply


async def test_faq_fallback_skips_when_score_too_low(fakes):
    """fallback 意图，但 FAQ 分数不够 -> 保持原兜底，不用 FAQ。"""
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("学费是多少？", "标准学费 12800 元。", 0.3)]
    )
    service = build_service(fakes, classify=lambda m: "fallback", reply="")
    reply = await service.chat("学费多少钱", "conv-1")
    assert "不太有把握" in reply.reply
    assert "12800" not in reply.reply


async def test_faq_fallback_does_not_hijack_category_selection(fakes):
    """选方向（命中分类名）时不能被 FAQ 抢，仍走方向状态机。"""
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("AI有哪些岗位？", "AI 有这些岗位……", 0.99)]
    )
    service = build_service(fakes, classify=lambda m: "direction_guide", reply="")
    reply = await service.chat("后端开发", "conv-1")
    assert reply.intent == "direction_guide"
    assert reply.state["level1_id"] == "be"
    assert reply.options == [{"id": "be_java", "name": "Java 后端工程师"}]
    assert "AI 有这些岗位" not in reply.reply


async def test_faq_fallback_answers_direction_guide_non_selection(fakes):
    """direction_guide 但不是选分类、且 FAQ 高置信命中 -> 用 FAQ 回答。"""
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("课程涉及哪些内容？学习范围是什么？", "课程涵盖全栈内容。", 0.8)]
    )
    service = build_service(fakes, classify=lambda m: "direction_guide", reply="")
    reply = await service.chat("课程涉及哪些内容？", "conv-1")
    assert "全栈" in reply.reply


async def test_course_intro_low_faq_score_not_hijacked(fakes):
    """course_intro 且 FAQ 分数低（像“有什么课程？”0.647 这种）→ 不抢，仍走课程推荐/引导。"""
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("课程有效期 24 个月是什么意思？", "服务期是 24 个月。", 0.6)]
    )
    service = build_service(fakes, classify=lambda m: "course_intro", reply="")
    reply = await service.chat("有什么课程？", "conv-1")
    assert "方向" in reply.reply
    assert "24 个月" not in reply.reply


async def test_faq_fallback_answers_course_intro_high_score(fakes):
    """course_intro 但 FAQ 高置信命中（像“课程涉及哪些内容”0.744 这种）→ 用 FAQ 回答。"""
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("课程涉及哪些内容？学习范围是什么？", "课程涵盖全栈内容。", 0.8)]
    )
    service = build_service(fakes, classify=lambda m: "course_intro", reply="")
    reply = await service.chat("课程涉及哪些内容？", "conv-1")
    assert "全栈" in reply.reply


# ---------- 整改单 ZG-04 / ZG-06 / ZG-07 测试 ----------


async def test_lead_save_includes_conversation_id(fakes):
    """ZG-04：留资保存的线索里要带上会话编号，方便后台反查对话。"""
    service = build_service(fakes, classify=lambda m: "lead_capture")
    reply = await service.chat("我电话13812345678", "conv-abc")

    assert reply.lead_saved is True
    assert fakes["lead"].saved
    assert fakes["lead"].saved[0].conversation_id == "conv-abc"


async def test_empty_message_is_friendly_and_not_recorded(fakes):
    """ZG-06：只发空格应得到友好提示，且不落会话记录。"""
    service = build_service(fakes)
    reply = await service.chat(" ", "conv-1")

    assert "空" in reply.reply
    assert reply.recorded is False
    assert fakes["conversation"].messages == []


class RaisingFaqRetriever:
    """假 FAQ 检索：一查就抛异常，模拟检索器内部出错。"""

    async def search(self, question, top_k=3):
        raise RuntimeError("faq index down")


async def test_unexpected_error_returns_degraded_reply(fakes):
    """ZG-07：路由里出现没预料到的错误 -> 降级话术，而不是抛 500。"""
    fakes["faq"] = RaisingFaqRetriever()
    service = build_service(fakes, classify=lambda m: "fallback")
    reply = await service.chat("学费多少钱", "conv-1")
    assert "网络繁忙" in reply.reply


class RaisingConversationRepository:
    """假会话仓储：写消息就抛异常，模拟数据库挂了。"""

    def __init__(self):
        self.history = []

    async def append_message(self, *, role, message, conversation_id, source_refs=None):
        raise RuntimeError("db down")

    async def list_user_messages(self, conversation_id):
        return []


async def test_conversation_failure_still_returns_reply(fakes):
    """ZG-07：会话记录写失败时，仍要返回友好回复，且 recorded=False，不抛 500。"""
    fakes["conversation"] = RaisingConversationRepository()
    service = build_service(fakes, classify=lambda m: "study_faq")
    reply = await service.chat("学多长时间", "conv-1")
    assert reply.reply
    assert reply.recorded is False


async def test_category_selection_wins_even_when_misclassified(fakes):
    """N-02：即使意图被误判成 fallback，选分类的消息仍要优先走方向状态机、记住选择。"""
    # FAQ 里放一条高相似度的条目，如果护栏没生效，会被 FAQ 抢答成“AI 有这些岗位”
    fakes["faq"] = FakeFaqRetriever(
        entries=[_faq("AI有哪些岗位？", "AI 有这些岗位……", 0.99)]
    )
    service = build_service(fakes, classify=lambda m: "fallback", reply="")

    reply = await service.chat("后端开发", "conv-1")

    assert reply.intent == "direction_guide"
    assert reply.state["level1_id"] == "be"
    assert reply.options == [{"id": "be_java", "name": "Java 后端工程师"}]


# ---------- 第三轮整改 A-1 / A-2 / A-3 / B-1 ~ B-6 测试 ----------


class FailingStateStore:
    """假状态缓存：一读/写就抛异常，模拟 Redis 挂掉。"""

    async def get(self, key):
        raise RuntimeError("cache down")

    async def set(self, key, value, ttl=None):
        raise RuntimeError("cache down")


async def test_lead_save_survives_cache_failure(fakes):
    """A-1：缓存挂了，留资仍能落库，对话不降级。"""
    fakes["state"] = FailingStateStore()
    service = build_service(fakes, classify=lambda m: "lead_capture")

    reply = await service.chat("我手机号 13812345678", "conv-1")

    assert reply.lead_saved is True
    assert fakes["lead"].saved


async def test_lead_dedup_uses_database_after_cache_cleared(fakes):
    """A-2：缓存过期/清空后，数据库里已有的联系方式不会再次落库。"""
    service = build_service(fakes, classify=lambda m: "lead_capture")
    await service.chat("我手机号 13812345678", "conv-1")
    assert len(fakes["lead"].saved) == 1

    # 模拟缓存过期/重启：清空状态缓存（数据库里的线索还在）
    fakes["state"].data.clear()
    await service.chat("我手机号 13812345678", "conv-1")

    assert len(fakes["lead"].saved) == 1


async def test_stale_state_is_cleared_and_reguides(fakes):
    """A-3：state 里是失效旧 id 时，清空并重新给出方向选项（不出现空选项）。"""
    service = build_service(fakes, classify=lambda m: "direction_guide")
    await fakes["state"].set(
        "sales:state:conv-1", {"level1_id": "old-fallback-id", "level2_id": "old-2"}
    )

    # 用一句“不是问句、也不匹配分类”的话，验证状态被清掉后重新给出一级选项
    reply = await service.chat("我想学点技术", "conv-1")

    assert reply.options == [{"id": "be", "name": "后端开发"}]
    assert reply.state["level1_id"] is None


async def test_question_is_not_treated_as_category_selection(fakes):
    """B-1：带疑问语气的句子不会被当成选分类。"""
    fakes["course"].level1 = [Category(id="fe", name="前端开发")]
    fakes["course"].level2_map = {"fe": [Category(id="js", name="JavaScript")]}
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "fe", "level2_id": None})
    service = build_service(fakes, classify=lambda m: "fallback", reply="")

    reply = await service.chat("JavaScript 和 Java 有什么区别？", "conv-1")

    assert reply.state["level2_id"] is None
    assert "已选" not in reply.reply


def test_prompts_mask_phone_numbers():
    """B-2：发给大模型的最近对话 / 本轮输入里，手机号已脱敏。"""
    recent = [{"role": "user", "message": "我的手机号是 13812345678"}]

    block = SalesService._context_block(recent)
    intent_prompt = SalesService._intent_user_prompt("再确认一下 13987654321", None, recent)

    for text in (block, intent_prompt):
        assert "13812345678" not in text
        assert "138****5678" in text
    assert "13987654321" not in intent_prompt
    assert "139****4321" in intent_prompt


async def test_degraded_reply_has_only_one_contact_cta(fakes):
    """B-5：降级回复不再追加第二句「请留下联系方式」。"""
    service = build_service(fakes)
    service.llm = RaisingLLM()

    reply = await service.chat("我想学编程", "conv-1")

    assert "网络繁忙" in reply.reply
    assert "如果想要深入了解课程，请留下联系方式" not in reply.reply


class IntentPromptCapturingLLM:
    """记录「意图识别」收到的提示词，方便断言有没有带上分类名称。"""

    def __init__(self):
        self.last_prompt: str | None = None

    async def __call__(self, messages, temperature=None, *, source=None):
        self.last_prompt = messages[-1]["content"]
        return "fallback"


async def test_intent_prompt_uses_category_name(fakes):
    """B-6：意图上下文里带分类名称（而不只是长数字 id）。"""
    from contexts.sales_assistant.domain.state import SalesState

    service = build_service(fakes)
    service.llm = IntentPromptCapturingLLM()

    await service._classify_intent("想学后端", SalesState(level1_id="be"), [])

    assert service.llm.last_prompt is not None
    assert "后端开发" in service.llm.last_prompt


async def test_lead_uses_level1_when_only_level1_selected(fakes):
    """B-6：只选了一级方向就留资时，category_id 回退记录一级 id。"""
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": None})
    service = build_service(fakes, classify=lambda m: "lead_capture")

    reply = await service.chat("我手机号 13812345678", "conv-1")

    assert reply.lead_saved is True
    assert fakes["lead"].saved[0].category_id == "be"


# ---------- 第四轮整改：LLM 降级 / 问句护栏 / 简称匹配 / 微信脱敏 ----------


def test_prompts_mask_wechat():
    """微信号也要在发给大模型的上下文里脱敏。"""
    recent = [{"role": "user", "message": "我微信是 xiaoming6688"}]
    block = SalesService._context_block(recent)
    assert "xiaoming6688" not in block
    assert "xia****6688" in block


async def test_llm_unavailable_faq_returns_raw_answer(fakes):
    """意图识别失败（LLM 挂了）：能命中 FAQ 时返回 FAQ 原文答案，而不是“网络繁忙”。"""
    fakes["faq"].entries = [_faq("学费多少", "标准学费 12800 元", 0.9)]
    service = build_service(fakes)
    service.llm = RaisingLLM()

    reply = await service.chat("学费多少", "conv-1")

    assert "标准学费 12800 元" in reply.reply
    assert "网络繁忙" not in reply.reply


async def test_llm_unavailable_direction_uses_deterministic_rule(fakes):
    """意图识别失败：能匹配分类时仍返回方向选项，而不是“网络繁忙”。"""
    service = build_service(fakes)
    service.llm = RaisingLLM()

    reply = await service.chat("后端开发", "conv-1")

    assert reply.intent == "direction_guide"
    assert reply.options == [{"id": "be_java", "name": "Java 后端工程师"}]


async def test_llm_unavailable_course_returns_names(fakes):
    """意图识别失败：已经选好二级时返回课程名，而不是“网络繁忙”。"""
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})
    service = build_service(fakes)
    service.llm = RaisingLLM()

    reply = await service.chat("有什么课", "conv-1")

    assert "Java 后端工程师" in reply.reply
    assert "网络繁忙" not in reply.reply


async def test_faq_generation_failure_returns_raw_answer(fakes):
    """意图识别正常，但生成 FAQ 话术失败：退回 FAQ 原文答案。"""
    fakes["faq"].entries = [_faq("学费多少", "标准学费 12800 元", 0.9)]
    service = build_service(fakes, classify=lambda m: "enrollment_faq")
    service.llm = IntentOnlyLLM("enrollment_faq")

    reply = await service.chat("学费多少", "conv-1")

    assert "标准学费 12800 元" in reply.reply
    assert "网络繁忙" not in reply.reply


async def test_course_pitch_generation_failure_returns_names(fakes):
    """意图识别正常，但生成课程话术失败：退回课程名列表。"""
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "be", "level2_id": "be_java"})
    service = build_service(fakes, classify=lambda m: "course_intro")
    service.llm = IntentOnlyLLM("course_intro")

    reply = await service.chat("有什么课", "conv-1")

    assert "Java 后端工程师" in reply.reply
    assert "网络繁忙" not in reply.reply


async def test_direction_guide_question_not_treated_as_selection(fakes):
    """B-1 修复：走方向引导分支时，问句也不应该被当成选了某个分类。"""
    fakes["course"].level1 = [Category(id="fe", name="前端开发")]
    fakes["course"].level2_map = {"fe": [Category(id="js", name="JavaScript")]}
    await fakes["state"].set("sales:state:conv-1", {"level1_id": "fe", "level2_id": None})
    service = build_service(fakes, classify=lambda m: "direction_guide", reply="")

    reply = await service.chat("JavaScript 和 Java 有什么区别？", "conv-1")

    assert reply.state["level2_id"] is None
    assert "已选" not in reply.reply


def test_match_category_accepts_short_names():
    """分类名比用户输入长时，也能用简称反向匹配；多个候选时不乱猜。"""
    fe = Category(id="fe", name="前端开发")
    assert SalesService._match_category("前端", [fe]) == fe
    assert SalesService._match_category("大模型应用开发", [Category(id="ai", name="大模型应用开发岗")]).id == "ai"
    assert (
        SalesService._match_category("Java", [Category(id="a", name="Java基础"), Category(id="b", name="JavaEE")])
        is None
    )


def test_match_category_reverse_strips_punctuation_and_prefix():
    """N5-4：反向匹配先去标点、去“我想学”前缀，并支持 js 别名。"""
    fe = Category(id="fe", name="前端开发")
    js = Category(id="2114657205011783682", name="JavaScript")
    assert SalesService._match_category("前端。", [fe]) == fe
    assert SalesService._match_category("我想学前端", [fe]) == fe
    assert SalesService._match_category("js", [js]) == js


async def test_ensure_state_valid_skips_when_catalog_fallback(fakes):
    """N5-2：课程接口故障（兜底树）时，不要清掉用户真实的选择。"""
    from contexts.sales_assistant.domain.state import SalesState

    fakes["course"].used_fallback = True
    service = build_service(fakes)
    state = SalesState(level1_id="real-level1", level2_id="real-level2")

    await service._ensure_state_valid(state)

    assert state.level1_id == "real-level1"
    assert state.level2_id == "real-level2"
