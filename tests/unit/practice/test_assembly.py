"""组合根辅助测试：build_practice_service 正确装配端口与素材源。"""

import pytest

from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
from contexts.self_practice.application.service import PracticeService
from contexts.self_practice.infrastructure.assembly import build_practice_service
from contexts.self_practice.infrastructure.course_source import MockCourseContentSource
from shared.infrastructure.config.settings import Settings

MANAGED_ENV = (
    "PRACTICE_QUOTA_ENABLED",
    "COURSE_SOURCE",
    "MOCK_COURSE_FILE",
    "COURSE_MOCK_FALLBACK",
    "COURSE_API_TOKEN",
    "EXAM_EXPECTED_ITEM_COUNT",
)


@pytest.fixture(autouse=True)
def clean_module_env(monkeypatch):
    """清除本机模块环境变量，保证默认来源为 mock。"""
    for name in MANAGED_ENV:
        monkeypatch.delenv(name, raising=False)


def test_build_practice_service_wires_adapters_and_source():
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url="sqlite+aiosqlite:///:memory:",
    )
    generation = ExamPaperGeneratorAdapter()
    grading = ExamGradingAdapter()
    service = build_practice_service(
        generation=generation, grading=grading, settings=settings
    )
    assert isinstance(service, PracticeService)
    assert service.generation is generation
    assert service.grading is grading
    assert isinstance(service.course_source, MockCourseContentSource)
    assert service.settings.course_source == "mock"


def test_build_practice_service_request_mode_has_no_source(monkeypatch):
    monkeypatch.setenv("COURSE_SOURCE", "request")
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url="sqlite+aiosqlite:///:memory:",
    )
    service = build_practice_service(
        generation=ExamPaperGeneratorAdapter(),
        grading=ExamGradingAdapter(),
        settings=settings,
    )
    assert service.course_source is None
