"""课程素材源：请求内联 / 虚拟快照 / 真实接口 + 回退。

本文件属于 self_practice 的 infrastructure 层，实现 domain 的 CourseContentSource
端口。三种来源由模块配置 ``COURSE_SOURCE`` 选择；请求内联由应用层优先处理，不经过
本文件。真实接口按码帮智平台约定在 header 中发送 ``token``（``COURSE_API_TOKEN``），
路径为 ``/eduvod/video/getFrontVideoList/{course_id}/1/100``。

安全：快照只含课程内容，不含学生数据；Token 只从环境读取，不落库、不写日志。
"""

import json
import logging
from pathlib import Path
from typing import Any

from contexts.self_practice.domain.errors import CourseContentUnavailable
from contexts.self_practice.infrastructure.settings import PracticeSettings

logger = logging.getLogger(__name__)

# 码帮智平台视频列表接口路径；认证头为 token（见 docs/接口清单.xlsx）。
COURSE_VIDEO_LIST_PATH = "/eduvod/video/getFrontVideoList/{course_id}/1/100"


class MockCourseContentSource:
    """读取内置虚拟快照（默认 docs/模拟题库数据.json）。"""

    def __init__(self, file_path: Path):
        """保存快照路径。

        参数:
            file_path: 快照 JSON 路径；不存在或损坏时在 fetch 阶段报错。
        """
        self.file_path = Path(file_path)
        self._payload: dict[str, Any] | None = None  # 进程内只读缓存，避免重复读盘
        self._cache_by_course: dict[str, list[dict[str, Any]]] = {}

    async def fetch(self, course_id: str) -> list[dict[str, Any]]:
        """按 course_id 过滤快照条目。

        参数:
            course_id: 外部课程 ID。

        返回:
            list[dict[str, Any]]: 标准化素材条目。

        异常:
            CourseContentUnavailable: 文件缺失/JSON 损坏/无该课程条目。
        """
        if course_id in self._cache_by_course:
            return [dict(item) for item in self._cache_by_course[course_id]]
        payload = self._load_payload()
        items = payload.get("items")
        if not isinstance(items, list):
            raise CourseContentUnavailable("课程快照缺少 items")
        normalized = [
            _normalize_item(item)
            for item in items
            if isinstance(item, dict) and _item_course_id(item, payload) in {"", course_id}
        ]
        if not normalized:
            raise CourseContentUnavailable(f"课程快照没有 course_id={course_id} 的内容")
        self._cache_by_course[course_id] = normalized
        return [dict(item) for item in normalized]

    def _load_payload(self) -> dict[str, Any]:
        """加载并缓存快照 JSON，兼容 ``data`` 包裹与顶层直存两种结构。

        返回:
            dict[str, Any]: 含 items 的快照对象。

        异常:
            CourseContentUnavailable: 文件不可读或不是 JSON 对象。
        """
        if self._payload is not None:
            return self._payload
        try:
            payload = json.loads(self.file_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CourseContentUnavailable("课程快照文件不可用") from exc
        if not isinstance(payload, dict):
            raise CourseContentUnavailable("课程快照格式无效")
        # 仓库实际快照为顶层 items；设计文档提到 data 节，两种都兼容。
        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        self._payload = data
        return data


class HttpCourseContentSource:
    """调用真实外部课程接口获取视频列表。"""

    def __init__(self, client, settings: PracticeSettings):
        """保存公共 HTTP 客户端与模块配置。

        参数:
            client: shared.infrastructure.http.client.HTTPClient；不可用时为 None。
            settings: 模块配置，提供 base_url 与 token。
        """
        self.client = client
        self.settings = settings

    async def fetch(self, course_id: str) -> list[dict[str, Any]]:
        """调用 getFrontVideoList 并映射为内部素材条目。

        参数:
            course_id: 外部课程 ID。

        返回:
            list[dict[str, Any]]: 标准化素材条目。

        异常:
            CourseContentUnavailable: 缺凭证、网络/HTTP 失败、success=false 或 items 缺失。
        """
        if self.client is None:
            raise CourseContentUnavailable("课程接口客户端未配置")
        if not self.settings.course_api_token:
            raise CourseContentUnavailable("缺少课程接口凭证")
        path = COURSE_VIDEO_LIST_PATH.format(course_id=course_id)
        headers = {"token": self.settings.course_api_token}
        try:
            payload = await self.client.post(path, headers=headers)
        except Exception as exc:  # 公共 HTTPClient 已把细节转成 ExternalServiceError
            raise CourseContentUnavailable("课程接口请求失败") from exc
        if not isinstance(payload, dict) or payload.get("success") is False:
            raise CourseContentUnavailable("课程接口返回失败")
        # 平台部分接口直接返回分页对象，部分包在 data 中；两种都兼容。
        body = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        items = body.get("items")
        if not isinstance(items, list) or not items:
            raise CourseContentUnavailable("课程接口没有返回视频列表")
        normalized = [
            _normalize_item(item)
            for item in items
            if isinstance(item, dict) and _item_course_id(item, body) in {"", course_id}
        ]
        if not normalized:
            raise CourseContentUnavailable("课程接口没有该课程的内容")
        return normalized


class FallbackCourseContentSource:
    """http 失败时按配置回退 mock。"""

    def __init__(self, primary, fallback, enabled: bool):
        """保存主来源、回退来源与开关。

        参数:
            primary: 真实接口来源。
            fallback: 虚拟快照来源。
            enabled: 是否允许回退（COURSE_MOCK_FALLBACK）。
        """
        self.primary = primary
        self.fallback = fallback
        self.enabled = enabled

    async def fetch(self, course_id: str) -> list[dict[str, Any]]:
        """优先真实接口，失败时按开关回退快照。

        参数:
            course_id: 外部课程 ID。

        返回:
            list[dict[str, Any]]: 标准化素材条目。

        异常:
            CourseContentUnavailable: 关闭回退或回退来源也失败。
        """
        try:
            return await self.primary.fetch(course_id)
        except Exception as exc:
            if not self.enabled:
                if isinstance(exc, CourseContentUnavailable):
                    raise
                raise CourseContentUnavailable("课程接口请求失败") from exc
            logger.warning(
                "practice_course_source_fallback",
                extra={"course_id": course_id, "reason": type(exc).__name__},
            )
            return await self.fallback.fetch(course_id)


def build_course_source(settings: PracticeSettings, http_client=None):
    """按配置构造素材源。

    参数:
        settings: 模块配置。
        http_client: 公共课程 HTTP 客户端；http 模式需要，其他模式可为 None。

    返回:
        CourseContentSource | None: request 模式返回 None（只用请求内联内容）。
    """
    if settings.course_source == "request":
        return None
    mock_source = MockCourseContentSource(settings.mock_course_file)
    if settings.course_source == "mock":
        return mock_source
    http_source = HttpCourseContentSource(http_client, settings)
    return FallbackCourseContentSource(http_source, mock_source, settings.mock_fallback)


def _item_course_id(item: dict[str, Any], payload: dict[str, Any]) -> str:
    """取条目所属课程 ID，条目缺失时回落到响应的 courseId。

    参数:
        item: 外部或快照条目。
        payload: 快照/响应顶层对象。

    返回:
        str: 课程 ID；两边都没有时为空字符串。
    """
    value = item.get("courseId", payload.get("courseId"))
    return "" if value is None else str(value)


def _normalize_item(item: dict[str, Any]) -> dict[str, Any]:
    """把外部字段映射为内部素材条目。

    参数:
        item: 外部/快照单条记录，字段名可能是 videoSourceId/courseDocument 等。

    返回:
        dict[str, Any]: video_id/chapter_id/title/content/summary/duration_seconds。
    """
    duration = item.get("duration", item.get("duration_seconds"))
    try:
        duration_seconds = float(duration) if duration is not None else None
    except (TypeError, ValueError):
        duration_seconds = None
    return {
        "video_id": str(item.get("videoSourceId") or item.get("video_id") or ""),
        "chapter_id": None
        if item.get("chapterId", item.get("chapter_id")) is None
        else str(item.get("chapterId", item.get("chapter_id"))),
        "title": str(item.get("title") or ""),
        "content": str(item.get("courseDocument") or item.get("content") or ""),
        "summary": str(item.get("summary") or ""),
        "duration_seconds": duration_seconds,
    }
