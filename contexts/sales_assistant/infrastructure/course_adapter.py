"""课程目录适配器：实现 CourseCatalogPort，提供“真实接口”和“本地 mock”两套实现。

开发 / 测试用 MockCourseCatalogAdapter（读 data/mock_courses.json，不联网）；
联调 / 上线用 CourseApiAdapter（调外部课程接口，失败时回落内置兜底树）。
"""

import asyncio
import json
from dataclasses import asdict
from pathlib import Path

from contexts.sales_assistant.domain import classifier_tree
from contexts.sales_assistant.domain.ports import Category, Course, CourseCatalogPort
from shared.infrastructure.http.client import HTTPClient

# 数据目录：本文件在 infrastructure/ 下，向上一级就是 contexts/sales_assistant
_DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class MockCourseCatalogAdapter:
    """开发 / 测试用：从 data/mock_courses.json 读本地假数据，完全不联网。"""

    def __init__(self, data_path: Path | None = None) -> None:
        path = data_path or (_DATA_DIR / "mock_courses.json")
        with open(path, encoding="utf-8") as file:
            data = json.load(file)

        # 把 JSON 转成领域对象（字段名和 mock_courses.json 一一对应）
        self._level1 = [Category(**item) for item in data.get("level1", [])]
        self._level2 = {
            key: [Category(**item) for item in items]
            for key, items in data.get("level2", {}).items()
        }
        self._courses = {
            key: [Course(**item) for item in items]
            for key, items in data.get("courses", {}).items()
        }

    async def get_level1(self) -> list[Category]:
        """取一级方向列表。"""
        return list(self._level1)

    async def get_level2(self, parent_id: str) -> list[Category]:
        """取某个一级方向下的二级岗位列表。"""
        return list(self._level2.get(parent_id, []))

    async def get_courses(self, level2_id: str) -> list[Course]:
        """取某个二级岗位下的课程列表。"""
        return list(self._courses.get(level2_id, []))


class CourseApiAdapter:
    """联调 / 上线用：调外部课程接口。

    真实接口的 URL / 参数 / 认证还没确认，所以这里先“回落内置兜底树”保证对话不中断；
    等接口确认后，把对应方法里的 HTTP 调用补上即可（http_client 已注入备用）。
    """

    def __init__(self, http_client: HTTPClient | None = None) -> None:
        self.http_client = http_client

    async def get_level1(self) -> list[Category]:
        # 真实接口待确认，先用兜底树
        return classifier_tree.get_level1()

    async def get_level2(self, parent_id: str) -> list[Category]:
        return classifier_tree.get_level2(parent_id)

    async def get_courses(self, level2_id: str) -> list[Course]:
        # 真实课程接口待确认，暂返回空 -> 上层走“无匹配课程，如实告知”
        return []


class CachedCourseCatalog:
    """给“分类树”加缓存（多个用户同时问课程，只打一次外部接口）。

    注意：只缓存分类树（一级 / 二级）；课程列表按需求“实时查询”，不缓存。
    """

    def __init__(self, inner: CourseCatalogPort, cache, ttl: int = 300) -> None:
        self._inner = inner          # 真正的课程目录（真实接口 / mock）
        self._cache = cache          # 缓存（CachePort：get / set，支持 TTL）
        self._ttl = ttl              # 缓存有效期（秒）
        self._lock = asyncio.Lock()  # 一把锁，防“击穿”

    async def _get_or_fetch(self, key: str, fetch, load):
        """先查缓存 -> 没有就排队去取 -> 取完存缓存再返回。

        参数：
            key   缓存里的名字
            fetch 真正去取数据的函数（返回对象列表）
            load  把缓存里的字典还原成对象的函数（如 Category / Course）
        """
        cached = await self._cache.get(key)
        if cached is not None:
            return [load(item) for item in cached]

        # 没命中就排队：同一时刻只放一个去取（防击穿）
        async with self._lock:
            # 排队进来后再查一次：可能刚才已经有人取好了
            cached = await self._cache.get(key)
            if cached is not None:
                return [load(item) for item in cached]

            items = await fetch()
            # 缓存只能存 JSON（字典/列表），存之前把对象转成字典
            await self._cache.set(key, [asdict(item) for item in items], ttl=self._ttl)
            return items

    async def get_level1(self) -> list[Category]:
        """缓存：一级分类树。"""
        return await self._get_or_fetch(
            "course:level1",
            self._inner.get_level1,
            lambda item: Category(**item),
        )

    async def get_level2(self, parent_id: str) -> list[Category]:
        """缓存：二级分类树。"""
        return await self._get_or_fetch(
            f"course:level2:{parent_id}",
            lambda: self._inner.get_level2(parent_id),
            lambda item: Category(**item),
        )

    async def get_courses(self, level2_id: str) -> list[Course]:
        """不缓存：课程列表实时查询（需求要求）。"""
        return await self._inner.get_courses(level2_id)
