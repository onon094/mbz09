"""测试：POST /api/v1/sales/chat（临时 FastAPI + 覆盖依赖，不碰真实 LLM / DB）。"""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from contexts.sales_assistant.application.service import SalesService
from contexts.sales_assistant.infrastructure.course_adapter import MockCourseCatalogAdapter
from contexts.sales_assistant.infrastructure.faq_retriever import LocalFaqRetriever
from contexts.sales_assistant.infrastructure.vector_faq_retriever import AsyncLocalFaqRetriever
from contexts.sales_assistant.infrastructure.vip_reporter import FakeVipReporter
from contexts.sales_assistant.interface.dependencies import get_sales_service
from contexts.sales_assistant.interface.router import router

# ---------- 假实现（测试替身） ----------

class FakeLLM:
    """假 LLM：意图识别返回预设意图，生成话术返回预设文本。"""

    def __init__(self, intent="direction_guide", reply="测试回复"):
        self.intent = intent
        self.reply = reply

    async def __call__(self, messages, temperature=None, *, source=None):
        system = messages[0]["content"] if messages else ""
        if "意图识别" in system:
            return self.intent
        return self.reply


class FakeLeadRepository:
    def __init__(self):
        self.saved = []

    async def save(self, lead):
        self.saved.append(lead)
        return "lead-1"

    async def exists(self, conversation_id, contact):
        return False


class FakeConversationRepository:
    def __init__(self):
        self.messages = []

    async def append_message(self, *, role, message, conversation_id, source_refs=None):
        self.messages.append((role, message, conversation_id))

    async def list_user_messages(self, conversation_id):
        return []


class FakeStateStore:
    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ttl=None):
        self.data[key] = value


def make_app(intent="direction_guide", reply="测试回复"):
    """建一个只挂 sales router 的临时 FastAPI，用假实现覆盖 get_sales_service。"""
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    service = SalesService(
        llm=FakeLLM(intent=intent, reply=reply),
        course_catalog=MockCourseCatalogAdapter(),
        faq_retriever=AsyncLocalFaqRetriever(LocalFaqRetriever()),
        vip_report=FakeVipReporter(),
        lead_repository=FakeLeadRepository(),
        conversation_repository=FakeConversationRepository(),
        state_store=FakeStateStore(),
    )
    app.dependency_overrides[get_sales_service] = lambda: service
    return app


# ---------- 测试 ----------

_CONV_ID = "11111111-1111-4111-8111-111111111111"


def test_chat_direction_guide():
    """方向引导：返回固定引导语 + 一级方向选项。"""
    with TestClient(make_app(intent="direction_guide")) as client:
        resp = client.post(
            "/api/v1/sales/chat",
            json={"conversation_id": _CONV_ID, "message": "我想学编程"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == "direction_guide"
    assert data["options"][0]["name"] == "人工智能"
    assert "方向" in data["reply"]


def test_chat_lead_capture():
    """留资：返回 lead_saved=True + 脱敏联系方式。"""
    with TestClient(make_app(intent="lead_capture")) as client:
        resp = client.post(
            "/api/v1/sales/chat",
            json={"conversation_id": _CONV_ID, "message": "我手机号 13812345678"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["lead_saved"] is True
    assert data["contact_masked"] == "138****5678"


def test_chat_missing_message_returns_422():
    """缺 message 字段 -> 422 参数校验失败。"""
    with TestClient(make_app()) as client:
        resp = client.post(
            "/api/v1/sales/chat",
            json={"conversation_id": _CONV_ID},
        )
    assert resp.status_code == 422


def test_chat_invalid_conversation_id_returns_422():
    """B-3：conversation_id 不是合法 UUID -> 入口直接 422。"""
    with TestClient(make_app()) as client:
        resp = client.post(
            "/api/v1/sales/chat",
            json={"conversation_id": "not-a-uuid", "message": "我想学编程"},
        )
    assert resp.status_code == 422
