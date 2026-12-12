"""课程素材源测试：mock 快照、http 映射、回退与开关。"""

import json
from pathlib import Path

import pytest

from contexts.self_practice.domain.errors import CourseContentUnavailable
from contexts.self_practice.infrastructure.course_source import (
    FallbackCourseContentSource,
    HttpCourseContentSource,
    MockCourseContentSource,
    build_course_source,
)
from contexts.self_practice.infrastructure.settings import PracticeSettings

RAW_ITEMS = [
    {
        "videoSourceId": "v1",
        "chapterId": 1949,
        "title": "标题1",
        "duration": 431.019,
        "courseDocument": "正文1",
        "summary": "摘要1",
        "courseId": "course-1",
    },
    {
        "videoSourceId": "v2",
        "chapterId": "c2",
        "title": "标题2",
        "duration": "12.5",
        "courseDocument": "正文2",
        "summary": "摘要2",
        "courseId": "course-2",
    },
]


def settings(tmp_path: Path, **overrides) -> PracticeSettings:
    values = {
        "quota_enabled": True,
        "course_source": "mock",
        "mock_course_file": tmp_path / "course.json",
        "mock_fallback": True,
        "course_api_token": "token",
        "course_api_base_url": "https://example.test",
    }
    values.update(overrides)
    return PracticeSettings(**values)


def write_snapshot(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


async def test_mock_source_filters_by_course_and_normalizes(tmp_path):
    path = tmp_path / "course.json"
    write_snapshot(path, {"courseId": "course-1", "items": RAW_ITEMS})
    source = MockCourseContentSource(path)
    items = await source.fetch("course-1")
    assert len(items) == 1
    assert items[0] == {
        "video_id": "v1",
        "chapter_id": "1949",
        "title": "标题1",
        "content": "正文1",
        "summary": "摘要1",
        "duration_seconds": 431.019,
    }
    # 缓存命中返回副本，调用方修改不影响缓存。
    items[0]["title"] = "被修改"
    assert (await source.fetch("course-1"))[0]["title"] == "标题1"


async def test_mock_source_supports_data_wrapper_and_misses(tmp_path):
    path = tmp_path / "course.json"
    write_snapshot(path, {"data": {"items": RAW_ITEMS}})
    source = MockCourseContentSource(path)
    assert len(await source.fetch("course-2")) == 1
    with pytest.raises(CourseContentUnavailable):
        await source.fetch("missing-course")


async def test_mock_source_corrupt_or_missing_file(tmp_path):
    missing = MockCourseContentSource(tmp_path / "absent.json")
    with pytest.raises(CourseContentUnavailable):
        await missing.fetch("course-1")
    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("{not json", encoding="utf-8")
    with pytest.raises(CourseContentUnavailable):
        await MockCourseContentSource(corrupt_path).fetch("course-1")

    empty_path = tmp_path / "empty.json"
    write_snapshot(empty_path, {"items": []})
    with pytest.raises(CourseContentUnavailable):
        await MockCourseContentSource(empty_path).fetch("course-1")


class FakeHttpClient:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    async def post(self, path, headers=None, **kwargs):
        self.calls.append((path, headers))
        return self.payload


async def test_http_source_maps_fields_and_sends_token(tmp_path):
    client = FakeHttpClient({"success": True, "items": RAW_ITEMS})
    source = HttpCourseContentSource(client, settings(tmp_path, course_source="http"))
    items = await source.fetch("course-1")
    assert len(items) == 1
    path, headers = client.calls[0]
    assert path == "/eduvod/video/getFrontVideoList/course-1/1/100"
    assert headers == {"token": "token"}


async def test_http_source_supports_data_wrapper(tmp_path):
    client = FakeHttpClient(
        {"success": True, "data": {"courseId": "course-1", "items": RAW_ITEMS}}
    )
    source = HttpCourseContentSource(client, settings(tmp_path, course_source="http"))
    items = await source.fetch("course-1")
    assert len(items) == 1
    assert items[0]["video_id"] == "v1"


async def test_http_source_rejects_missing_token_and_failed_payload(tmp_path):
    with pytest.raises(CourseContentUnavailable):
        await HttpCourseContentSource(
            FakeHttpClient({}), settings(tmp_path, course_api_token="")
        ).fetch("course-1")
    for payload in (
        {"success": False, "code": 20081},
        {"success": True, "items": []},
        "not a dict",
    ):
        with pytest.raises(CourseContentUnavailable):
            await HttpCourseContentSource(
                FakeHttpClient(payload), settings(tmp_path)
            ).fetch("course-1")


class FailingPrimary:
    async def fetch(self, course_id):
        raise CourseContentUnavailable("primary down")


async def test_fallback_source_switches_to_mock(tmp_path):
    path = tmp_path / "course.json"
    write_snapshot(path, {"courseId": "course-1", "items": RAW_ITEMS})
    mock = MockCourseContentSource(path)
    fallback = FallbackCourseContentSource(FailingPrimary(), mock, enabled=True)
    assert len(await fallback.fetch("course-1")) == 1
    disabled = FallbackCourseContentSource(FailingPrimary(), mock, enabled=False)
    with pytest.raises(CourseContentUnavailable):
        await disabled.fetch("course-1")


def test_build_course_source_by_mode(tmp_path):
    assert build_course_source(settings(tmp_path, course_source="request")) is None
    assert isinstance(build_course_source(settings(tmp_path)), MockCourseContentSource)
    http_source = build_course_source(
        settings(tmp_path, course_source="http"), FakeHttpClient({})
    )
    assert isinstance(http_source, FallbackCourseContentSource)
