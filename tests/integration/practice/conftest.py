"""practice 集成测试夹具：临时 SQLite + 只挂 practice Router 的测试 app。

本文件属于 tests/integration/practice，仅服务本模块测试：
- 临时 SQLite 文件（开启外键，由公共 create_engine 处理），fixture 结束 dispose；
- 测试 FastAPI 只 include 本模块 Router，不改 api/main.py；
- 覆盖 get_db 指向临时 Session，身份仍走公共 get_current_user + 真实验签 Token；
- 用 AsyncMock/局部 async 函数替换生产者实际导入路径上的 ainvoke_llm，
  不访问真实模型或外网。
"""

import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from practice_fakes import FakeLLM
from sqlalchemy.ext.asyncio import async_sessionmaker

import contexts.exam_grading.infrastructure.adapter as grading_adapter_module
import contexts.exam_paper_generation.infrastructure.adapter as generation_adapter_module
from api.handlers import register_exception_handlers
from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.infrastructure.course_source import MockCourseContentSource
from contexts.self_practice.infrastructure.settings import PracticeSettings
from contexts.self_practice.interface.router import router
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import SysUser
from shared.infrastructure.db.session import create_engine
from shared.infrastructure.security.identity import issue_visitor_token
from shared.infrastructure.security.tokens import TokenService
from shared.infrastructure.web.dependencies import get_db

# 测试用 JWT 密钥，长度满足 HS256 与本地校验要求（不是生产密钥）。
JWT_KEY = "practice-testing-0123456789-ABCDEFG"
# 主测试学生与另一名学生，均为合法本地 UUID。
STUDENT_ID = "00000000-0000-4000-8000-000000000001"
OTHER_STUDENT_ID = "00000000-0000-4000-8000-000000000002"
# 虚拟课程 ID，与 mock 快照一致。
COURSE_ID = "course-mock-1"


def _write_mock_course(path) -> None:
    """写入 8 条课程素材，覆盖考试固定题量与章节信息。"""
    items = []
    for index in range(8):
        items.append(
            {
                "videoSourceId": f"video-{index + 1}",
                "chapterId": f"chapter-{index + 1}",
                "title": f"第{index + 1}讲",
                "duration": 400.0 + index,
                "courseDocument": f"第{index + 1}讲正文。" + "知识点内容" * 40,
                "summary": f"第{index + 1}讲摘要：" + "摘要内容" * 20,
                "courseId": COURSE_ID,
            }
        )
    payload = {"courseId": COURSE_ID, "items": items}
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def practice_settings(tmp_path) -> PracticeSettings:
    """模块私有配置：mock 素材源 + 默认限额，路径指向临时快照。"""
    snapshot = tmp_path / "mock_course.json"
    _write_mock_course(snapshot)
    return PracticeSettings(
        quota_enabled=True,
        course_source="mock",
        mock_course_file=snapshot,
        mock_fallback=True,
        course_api_token="",
        course_api_base_url="https://example.test",
        exam_expected_item_count=8,
    )


@pytest.fixture
async def env(tmp_path, monkeypatch, practice_settings):
    """搭建临时数据库、测试 app、真实鉴权 Token 与假模型。"""
    database_path = (tmp_path / "practice.db").as_posix()
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{database_path}",
        jwt_secret_key=JWT_KEY,
        redis_enabled=False,
        cache_backend="memory",
        memory_backend="memory",
    )
    engine = create_engine(settings)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with session_factory() as session, transaction(session):
        session.add_all(
            [
                SysUser(user_id=STUDENT_ID, username="student-1"),
                SysUser(user_id=OTHER_STUDENT_ID, username="student-2"),
            ]
        )

    fake_llm = FakeLLM()
    # 测试不依赖本机质量门禁开关；需要质量评审的用例会显式注入 QualityGate。
    monkeypatch.delenv("EXAM_QUALITY_REVIEW_MODE", raising=False)
    monkeypatch.setattr(generation_adapter_module, "ainvoke_llm", fake_llm)
    monkeypatch.setattr(grading_adapter_module, "ainvoke_llm", fake_llm)
    service = PracticeService(
        generation=ExamPaperGeneratorAdapter(),
        grading=ExamGradingAdapter(),
        settings=practice_settings,
        course_source=MockCourseContentSource(practice_settings.mock_course_file),
    )
    app = FastAPI()
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.practice_service = service
    app.include_router(router, prefix="/api/v1")
    register_exception_handlers(app)

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
            except BaseException:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    token_service = TokenService(settings)
    headers = {"Authorization": "Bearer " + token_service.issue(STUDENT_ID)}
    other_headers = {"Authorization": "Bearer " + token_service.issue(OTHER_STUDENT_ID)}
    visitor_id, visitor_token = issue_visitor_token(settings)
    visitor_headers = {"Authorization": "Bearer " + visitor_token}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield SimpleNamespace(
            app=app,
            client=client,
            settings=settings,
            practice_settings=practice_settings,
            service=service,
            session_factory=session_factory,
            fake_llm=fake_llm,
            headers=headers,
            other_headers=other_headers,
            visitor_headers=visitor_headers,
            visitor_id=visitor_id,
        )
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.fixture
def practice_payload():
    """构造默认练习请求：2 条内联素材，总长落在第一档。"""

    def build(content_chars: int = 300, video_count: int = 2) -> dict:
        return {
            "session_type": "practice",
            "course_id": "inline-course",
            "course_title": "内联课程",
            "chapter_id": "chapter-1",
            "videos": [
                {
                    "video_id": f"inline-video-{index + 1}",
                    "chapter_id": "chapter-1",
                    "title": f"内联第{index + 1}讲",
                    "course_document": "内联知识点" * (content_chars // 5),
                    "duration_seconds": 600.0,
                }
                for index in range(video_count)
            ],
        }

    return build


@pytest.fixture
def exam_payload():
    """构造默认考试请求：不传 videos，由 mock 素材源取该课程全部条目。"""
    return {
        "session_type": "chapter_exam",
        "course_id": COURSE_ID,
        "course_title": "章节考试课程",
        "chapter_id": "chapter-1",
    }
