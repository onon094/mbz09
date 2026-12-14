"""章节编码 → 章节名称：只读调用老师平台 `getChapterVideo`。

平台接口（本机 2026-12-14 实测，**GET**，无需 token）：

    GET {PLATFORM_API_BASE_URL}/eduservice/chapter/getChapterVideo/{courseId}
    200 {"success":true,"code":20000,"data":{"allChapterVideo":[
          {"id":"1949536597392482305","title":"第五模块: Transformer热身赛",
           "children":[{"id":"2038618646899777537","title":"1、seq2seq模型架构",...}]}]}}

`allChapterVideo[]` 的 `id` 就是 `practice_question.chapter_id`，`title` 是平台里
维护的章节名。学情页原先只能显示雪花编号，就是缺这一层映射。

两条纪律：
1. **只读外部数据**，不回写平台，也不落本地维表（数据库设计 v0.6 明确取消 chapter 表）；
2. **失败可用**：平台不可达 / 课程不属于平台时返回空映射，学情照常出数，标题降级展示。
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable
from typing import Any

logger = logging.getLogger(__name__)

#: 章节名变动远低于请求频率；5 分钟内复用，避免每次看学情都打一遍平台。
_TTL_SECONDS = 300.0
#: 失败负缓存：平台抖动时不要每个请求都等超时。
_FAILURE_TTL_SECONDS = 60.0


def chapter_titles(payload: Any) -> dict[str, str]:
    """从平台响应里抽出 `{章节id: 名称}`；兼容 `allChapterVideo/chapterList/items`。"""
    data = payload.get("data") if isinstance(payload, dict) else None
    if isinstance(data, dict):
        nodes = (
            data.get("allChapterVideo")
            or data.get("chapterList")
            or data.get("items")
            or []
        )
    elif isinstance(data, list):
        nodes = data
    else:
        nodes = []

    mapping: dict[str, str] = {}
    for node in nodes:
        if not isinstance(node, dict):
            continue
        # 父节点 = 章节（大章），children = 小节 / 视频。都入库，父名优先。
        _put(mapping, node)
        for child in node.get("children") or []:
            if isinstance(child, dict):
                # 有的练习按视频粒度带 chapter_id，小节标题也一并映射。
                _put(mapping, child)
    return mapping


def _put(mapping: dict[str, str], node: dict) -> None:
    raw_id = node.get("id") or node.get("chapterId") or node.get("videoId")
    raw_title = node.get("title") or node.get("name")
    if raw_id is None or not isinstance(raw_title, str) or not raw_title.strip():
        return
    mapping.setdefault(str(raw_id), raw_title.strip())


class PlatformChapterCatalog:
    """进程内带 TTL 的章节名缓存；实例间共享缓存，避免每请求重建。"""

    _cache: dict[str, tuple[float, dict[str, str]]] = {}
    _failed: dict[str, float] = {}
    _lock = asyncio.Lock()

    def __init__(self, http_client, base_url: str, ttl_seconds: float = _TTL_SECONDS) -> None:
        self._http = http_client
        self._base_url = (base_url or "").rstrip("/")
        self._ttl = ttl_seconds

    @classmethod
    def clear_cache(cls) -> None:
        cls._cache.clear()
        cls._failed.clear()

    async def names(self, course_ids: Iterable[str]) -> dict[str, str]:
        if not self._base_url:
            return {}
        merged: dict[str, str] = {}
        for course_id in dict.fromkeys(str(item) for item in course_ids if item):
            merged.update(await self._names_for_course(course_id))
        return merged

    async def _names_for_course(self, course_id: str) -> dict[str, str]:
        # 演示/本地种子课程的 id 不是平台雪花号（如 ai-fullstack），不白跑一次 404。
        if not course_id.isdigit():
            return {}

        now = time.monotonic()
        cached = self._cache.get(course_id)
        if cached and now - cached[0] < self._ttl:
            return cached[1]
        failed_at = self._failed.get(course_id)
        if failed_at is not None and now - failed_at < _FAILURE_TTL_SECONDS:
            return {}

        async with self._lock:
            now = time.monotonic()
            cached = self._cache.get(course_id)
            if cached and now - cached[0] < self._ttl:
                return cached[1]
            try:
                mapping = await self._fetch(course_id)
            except Exception as exc:  # noqa: BLE001 - 外部数据拿不到不能拖垮学情页
                logger.warning(
                    "chapter_catalog_unavailable",
                    extra={"course_id": course_id, "error": type(exc).__name__},
                )
                self._failed[course_id] = now
                return {}
            self._cache[course_id] = (now, mapping)
            self._failed.pop(course_id, None)
            return mapping

    async def _fetch(self, course_id: str) -> dict[str, str]:
        url = f"{self._base_url}/eduservice/chapter/getChapterVideo/{course_id}"
        return chapter_titles(await self._http.get(url))
