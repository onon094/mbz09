"""测试：课程分类树缓存 + 防击穿。"""

import asyncio

from contexts.sales_assistant.domain.ports import Category, Course
from contexts.sales_assistant.infrastructure.course_adapter import CachedCourseCatalog


class CountingCatalog:
    """会数“被调了几次”的假课程目录。"""

    def __init__(self):
        self.level1_calls = 0
        self.level2_calls = 0
        self.courses_calls = 0

    async def get_level1(self):
        self.level1_calls += 1
        return [Category(id="be", name="后端开发")]

    async def get_level2(self, parent_id):
        self.level2_calls += 1
        return [Category(id="be_java", name="Java 后端工程师")]

    async def get_courses(self, level2_id=None, level1_id=None):
        self.courses_calls += 1
        return [Course(name="Java 后端工程师", intro="Java 全栈课程")]


class FakeCache:
    """最简单的内存缓存，模拟 CachePort 的 get / set。"""

    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ttl=None):
        self.data[key] = value


async def test_second_call_uses_cache():
    """第二次取分类树，不再去调底层接口。"""
    inner = CountingCatalog()
    catalog = CachedCourseCatalog(inner, FakeCache())

    await catalog.get_level1()   # 第一次：真的取
    await catalog.get_level1()   # 第二次：走缓存

    assert inner.level1_calls == 1


async def test_concurrent_calls_fetch_once():
    """10 个并发请求同时问，底层接口只被调 1 次（防击穿）。"""
    inner = CountingCatalog()
    catalog = CachedCourseCatalog(inner, FakeCache())

    await asyncio.gather(*[catalog.get_level1() for _ in range(10)])

    assert inner.level1_calls == 1


async def test_courses_are_not_cached():
    """课程列表按需求“实时查询”，每次都会去调底层接口（不缓存）。"""
    inner = CountingCatalog()
    catalog = CachedCourseCatalog(inner, FakeCache())

    await catalog.get_courses("be_java")
    await catalog.get_courses("be_java")

    assert inner.courses_calls == 2
