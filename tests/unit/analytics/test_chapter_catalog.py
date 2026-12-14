"""章节名解析与分章节聚合：平台响应解析、缓存失败降级、按章汇总口径。"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from contexts.learning_analytics.domain.model.accuracy import Accuracy
from contexts.learning_analytics.domain.model.rows import AnswerRow
from contexts.learning_analytics.domain.service.answer_aggregator import chapter_overview
from contexts.learning_analytics.infrastructure.chapter_catalog import (
    PlatformChapterCatalog,
    chapter_titles,
)

# 平台实测响应（2026-12-14，GET /eduservice/chapter/getChapterVideo/{courseId}）
PLATFORM_PAYLOAD = {
    "success": True,
    "code": 20000,
    "data": {
        "allChapterVideo": [
            {
                "id": "1949536597392482305",
                "title": "第五模块: Transformer热身赛",
                "children": [
                    {"id": "2038618646899777537", "title": "1、seq2seq模型架构"},
                    {"id": "2038618646899777538", "title": "2、注意力机制"},
                ],
            }
        ]
    },
}


def _answer(chapter_id, correct, *, title=None, session_type="practice", qtype="indefinite"):
    return AnswerRow(
        chapter_id=chapter_id,
        chapter_title=title,
        question_type=qtype,
        session_type=session_type,
        is_correct=correct,
        score=None,
        answered_at=datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc),
    )


def test_chapter_titles_maps_chapter_and_children():
    titles = chapter_titles(PLATFORM_PAYLOAD)

    assert titles["1949536597392482305"] == "第五模块: Transformer热身赛"
    # 小节也映射，兼容按视频粒度带 chapter_id 的练习
    assert titles["2038618646899777537"] == "1、seq2seq模型架构"


def test_chapter_titles_tolerates_bad_payloads():
    assert chapter_titles(None) == {}
    assert chapter_titles({"data": {}}) == {}
    assert chapter_titles({"data": {"allChapterVideo": [None, {}, {"id": None}]}}) == {}


def test_chapter_overview_groups_and_sorts():
    answers = [
        _answer("ch_1", True, title="第一章", session_type="practice"),
        _answer("ch_1", False, title="第一章"),
        _answer("ch_1", True, title="第一章", qtype="saq"),
        _answer("ch_2", False, title="第二章"),
        _answer(None, True),  # 无章节归属：不计入任何章节（§8.4.3）
    ]

    chapters = chapter_overview(answers)

    assert [item.chapter_id for item in chapters] == ["ch_1", "ch_2"]
    first, second = chapters
    assert first.chapter_title == "第一章"
    assert (first.judged_total, first.judged_correct) == (3, 2)
    assert first.accuracy.value == Decimal("0.67")
    assert (second.judged_total, second.judged_correct) == (1, 0)


def test_chapter_overview_keeps_missing_title_empty():
    chapters = chapter_overview([_answer("1949536597392482305", False)])

    assert chapters[0].chapter_title is None
    assert chapters[0].display_title == "未命名章节"


class _FakeHttp:
    def __init__(self, payload=None, *, error: Exception | None = None) -> None:
        self.payload, self.error = payload, error
        self.urls: list[str] = []

    async def get(self, url: str):
        self.urls.append(url)
        if self.error is not None:
            raise self.error
        return self.payload


async def test_catalog_resolves_and_caches_per_course():
    PlatformChapterCatalog.clear_cache()
    http = _FakeHttp(PLATFORM_PAYLOAD)
    catalog = PlatformChapterCatalog(http, "https://platform.test/")

    first = await catalog.names(["1947866074820304898"])
    second = await catalog.names(["1947866074820304898"])

    assert first == second
    assert first["1949536597392482305"] == "第五模块: Transformer热身赛"
    assert http.urls == [
        "https://platform.test/eduservice/chapter/getChapterVideo/1947866074820304898"
    ]


async def test_catalog_skips_non_platform_course_ids():
    PlatformChapterCatalog.clear_cache()
    http = _FakeHttp(PLATFORM_PAYLOAD)
    catalog = PlatformChapterCatalog(http, "https://platform.test")

    # 演示课程 id（ai-fullstack）不是平台雪花号，不该白跑一次请求
    assert await catalog.names(["ai-fullstack", "c1"]) == {}
    assert http.urls == []


async def test_catalog_fails_open_without_base_url_or_platform():
    PlatformChapterCatalog.clear_cache()
    assert await PlatformChapterCatalog(_FakeHttp(PLATFORM_PAYLOAD), "").names(
        ["1947866074820304898"]
    ) == {}

    broken = PlatformChapterCatalog(_FakeHttp(error=TimeoutError("timeout")), "https://p.test")
    assert await broken.names(["1947866074820304898"]) == {}
    # 失败负缓存：同一课程短时间内不再打平台
    assert await broken.names(["1947866074820304898"]) == {}


def test_accuracy_precision_for_chapter_overview():
    chapters = chapter_overview([_answer("ch_1", True), _answer("ch_1", False), _answer("ch_1", False)])
    assert chapters[0].accuracy == Accuracy(Decimal("0.33"))
