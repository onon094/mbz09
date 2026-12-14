"""analytics 接口集成测试。

做法：
- 用独立 FastAPI 实例只挂本模块 router（不触碰 api/main.py）
- 覆盖 get_repository / get_llm / get_current_user 三个依赖
- 不连真实数据库、不调真实模型
- 断言响应直接是业务对象（无 code/message/data 信封），字段 snake_case
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

# 本机可能装到 fastapi 0.115.0 + starlette 1.x（与 pyproject 锁定的 fastapi==0.115.5
# 不一致），此时连 APIRouter() 都无法构造。这是环境问题，不是代码问题。
try:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.handlers import register_exception_handlers
    from contexts.learning_analytics.domain.model.rows import AnswerRow
    from contexts.learning_analytics.interface import dependencies as deps
    from contexts.learning_analytics.interface.router import router
    from shared.infrastructure.config.settings import get_settings
    from shared.infrastructure.web.dependencies import get_current_user, get_db, get_llm
except TypeError as exc:  # pragma: no cover - 环境不匹配时跳过
    pytest.skip(
        f"fastapi/starlette 版本不匹配，跳过接口集成测试: {exc}",
        allow_module_level=True,
    )


class FakeRepository:
    def __init__(self, answers: list[AnswerRow]) -> None:
        self._answers = answers

    async def overall_stat(self, student_id: str) -> tuple[int, int]:
        graded = [a for a in self._answers if a.is_correct is not None]
        return len(graded), len([a for a in graded if a.is_correct])

    async def subjective_average(self, student_id: str) -> Decimal | None:
        return Decimal("8.0") if self._answers else None

    async def last_answer_at(self, student_id: str) -> datetime | None:
        return max((a.answered_at for a in self._answers), default=None)

    async def answers(self, student_id: str, since: date | None = None):
        return list(self._answers)


class BrokenLlm:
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
        answered_at=datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc),
    )


def _build_app(repo: FakeRepository, *, with_user: bool = True) -> FastAPI:
    """只挂本模块 router 的临时应用。

    按 docs/team-agent-guide.md §6：「复用必要公共处理器」，
    因此注册公共异常处理器，让领域异常正确转成 403/401 的 JSON 契约。
    """
    app = FastAPI()
    # 公共 get_current_identity 会读 app.state.settings（匿名客服开关），
    # 临时应用需补齐，否则未带 token 的用例会 AttributeError 而非 401。
    app.state.settings = get_settings()
    app.include_router(router, prefix="/api/v1")
    register_exception_handlers(app)
    app.dependency_overrides[get_db] = lambda: None  # 本测试不连库
    app.dependency_overrides[deps.get_repository] = lambda: repo
    app.dependency_overrides[get_llm] = lambda: BrokenLlm()
    if with_user:
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id="stu_1")
    return app


@pytest.fixture()
def client() -> TestClient:
    answers = [_answer("c1", False) for _ in range(5)]
    return TestClient(_build_app(FakeRepository(answers)))


def test_profile_returns_bare_object(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_1/profile")
    assert resp.status_code == 200
    body = resp.json()
    # 成功直接返回业务对象，不应有 code/message/data 信封
    assert "data" not in body and "code" not in body
    assert body["student_id"] == "stu_1"
    assert body["accuracy"] == 0.0
    assert body["subjective_avg"] == 8.0


def test_time_ends_with_z(client: TestClient) -> None:
    body = client.get("/api/v1/analytics/students/stu_1/profile").json()
    assert body["last_active_at"].endswith("Z")


def test_forbidden_when_accessing_other_student(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_2/profile")
    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"


class _PermResult:
    def __init__(self, row) -> None:
        self._row = row

    def first(self):
        return self._row


class _PermSession:
    """只回答「该账号是否持有某权限码」的假会话。"""

    def __init__(self, row) -> None:
        self._row = row

    async def execute(self, stmt):
        return _PermResult(self._row)


def _admin_client(permission_row) -> TestClient:
    app = _build_app(FakeRepository([_answer("c1", True)]))
    app.dependency_overrides[get_db] = lambda: _PermSession(permission_row)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(user_id="admin_1")
    return TestClient(app)


def test_backoffice_with_permission_can_read_other_student() -> None:
    # 新管理后台的学员详情页按 admin:student:read 查看任意学员学情
    client = _admin_client(("admin:student:read",))

    for path in ("profile", "trend", "weaknesses"):
        resp = client.get(f"/api/v1/analytics/students/stu_9/{path}")
        assert resp.status_code == 200, path


def test_backoffice_without_permission_still_forbidden() -> None:
    client = _admin_client(None)

    resp = client.get("/api/v1/analytics/students/stu_9/profile")
    assert resp.status_code == 403
    assert resp.json()["code"] == "FORBIDDEN"


def test_trend_returns_snake_case_points(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_1/trend")
    assert resp.status_code == 200
    point = resp.json()["points"][0]
    assert set(point) == {"chapter_id", "chapter_title", "stat_date", "accuracy", "sample"}
    assert point["sample"] == 5


def test_weaknesses_fall_back_when_llm_fails(client: TestClient) -> None:
    resp = client.get("/api/v1/analytics/students/stu_1/weaknesses")
    assert resp.status_code == 200
    item = resp.json()["items"][0]
    assert item["source"] == "fallback"
    assert item["chapter_id"] == "c1"
    assert {a["type"] for a in item["actions"]} == {"practice", "review"}


def test_required_authentication() -> None:
    """未覆盖身份依赖、且请求不带 Authorization → 公共处理器返回 401。"""
    app = _build_app(FakeRepository([]), with_user=False)
    with TestClient(app) as bare:
        resp = bare.get("/api/v1/analytics/students/stu_1/profile")
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"
