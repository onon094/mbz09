"""analytics 接口集成测试。

做法：
- 用独立 FastAPI 实例只挂本模块 router（不触碰 api/main.py）
- 覆盖 get_repository / get_llm / get_current_user 三个依赖
- 不连真实数据库、不调真实模型
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

# 本机可能装到 fastapi 0.115.0 + starlette 1.x（与 pyproject 锁定的 fastapi==0.115.5
# 不一致），此时连 APIRouter() 都无法构造。这是环境问题，不是代码问题：
# CI 按 pyproject 安装后正常执行。
try:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from contexts.learning_analytics.domain.model.rows import AnswerRow
    from contexts.learning_analytics.interface import dependencies as deps
    from contexts.learning_analytics.interface.router import router
    from shared.infrastructure.web.dependencies import get_current_user, get_llm
except TypeError as exc:  # pragma: no cover - 环境不匹配时跳过
    pytest.skip(
        f"fastapi/starlette 版本不匹配，跳过接口集成测试: {exc}",
        allow_module_level=True,
    )


class FakeRepository:
    def __init__(self, answers: "list[AnswerRow]") -> None:
        self._answers = answers

    async def overall_stat(self, student_id: str) -> "tuple[int, int]":
        graded = [a for a in self._answers if a.is_correct is not None]
        return len(graded), len([a for a in graded if a.is_correct])

    async def subjective_average(self, student_id: str) -> "Decimal | None":
        return Decimal("8.0") if self._answers else None

    async def last_answer_at(self, student_id: str) -> "datetime | None":
        return max((a.answered_at for a in self._answers), default=None)

    async def answers(self, student_id: str, since: "date | None" = None):
        return list(self._answers)


class BrokenLlm:
    """模拟模型不可用，验证降级。"""

    async def ainvoke(self, messages, temperature=None) -> str:
        raise TimeoutError("llm timeout")


def _answer(chapter_id: str, correct: bool, session_type: str = "practice") -> AnswerRow:
    return AnswerRow(
        chapter_id=chapter_id,
        chapter_title=None,
        question_type="indefinite",
        session_type=session_type,
        is_correct=correct,
        score=None,
        answered_at=datetime(2026, 12, 1, 2, 0),
    )


@pytest.fixture()
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    answers = [_answer("c1", False) for _ in range(5)]
    app.dependency_overrides[deps.get_repository] = lambda: FakeRepository(answers)
    app.dependency_overrides[get_llm] = lambda: BrokenLlm()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id="stu_1")
    return TestClient(app)


def test_profile_returns_envelope(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_1/profile")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["studentId"] == "stu_1"
    assert body["data"]["accuracy"] == 0.0
    assert body["data"]["subjectiveAvg"] == 8.0


def test_forbidden_when_accessing_other_student(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_2/profile")
    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"


def test_trend_returns_camel_case_points(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_1/trend")
    assert resp.status_code == 200
    point = resp.json()["data"]["points"][0]
    assert set(point) == {"chapterId", "chapterTitle", "statDate", "accuracy", "sample"}
    assert point["sample"] == 5


def test_weaknesses_fall_back_when_llm_fails(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_1/weaknesses")
    assert resp.status_code == 200
    item = resp.json()["data"]["items"][0]
    assert item["source"] == "fallback"
    assert item["chapterId"] == "c1"
    assert item["chapterTitle"] is None
    assert {a["type"] for a in item["actions"]} == {"practice", "review"}


def test_required_authentication(client: TestClient) -> None:
    """未覆盖 get_current_user 时，缺 Authorization 必须 401。"""
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[deps.get_repository] = lambda: FakeRepository([])
    with TestClient(app) as bare:
        resp = bare.get("/api/v1/analytics/students/stu_1/profile")
    assert resp.status_code == 401
