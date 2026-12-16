"""测试：课程分类树缓存 + 防击穿。"""

import asyncio

from contexts.sales_assistant.domain.ports import Category, Course
from contexts.sales_assistant.infrastructure.course_adapter import (
    _FALLBACK_CACHE_TTL,
    CachedCourseCatalog,
)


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
    """最简单的内存缓存，模拟 CachePort 的 get / set；额外记录每次写入的 ttl。"""

    def __init__(self):
        self.data = {}
        self.ttls = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ttl=None):
        self.data[key] = value
        self.ttls[key] = ttl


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


# ---------- 第三轮整改 A-1 / A-3 ----------


class BrokenCache:
    """缓存一读/写就抛错，模拟 Redis 挂掉（A-1）。"""

    async def get(self, key):
        raise RuntimeError("cache down")

    async def set(self, key, value, ttl=None):
        raise RuntimeError("cache down")


class EmptyCatalog(CountingCatalog):
    """分类树返回空列表的假目录（A-3：空结果不写缓存）。"""

    async def get_level1(self):
        self.level1_calls += 1
        return []


async def test_cache_failure_does_not_break_catalog():
    """A-1：缓存挂了，仍然直接走底层接口拿数据，不中断。"""
    inner = CountingCatalog()
    catalog = CachedCourseCatalog(inner, BrokenCache())

    result = await catalog.get_level1()

    assert result and result[0].id == "be"
    assert inner.level1_calls == 1


async def test_fallback_results_are_cached_with_short_ttl():
    """N5-3：接口故障（兜底树）时写 30 秒“负缓存”，短时间复用，不再每条消息重打接口。"""
    inner = CountingCatalog()
    inner.used_fallback = True  # 模拟 CourseApiAdapter 走了兜底树
    cache = FakeCache()
    catalog = CachedCourseCatalog(inner, cache)

    await catalog.get_level1()
    await catalog.get_level1()

    assert inner.level1_calls == 1  # 第二次走负缓存，没再打底层接口
    assert "course:level1" in cache.data
    assert cache.ttls["course:level1"] == _FALLBACK_CACHE_TTL


async def test_cached_catalog_exposes_used_fallback():
    """N5-2：CachedCourseCatalog 能透传内部适配器的“是否走了兜底树”标记。"""
    normal = CachedCourseCatalog(CountingCatalog(), FakeCache())
    assert normal.used_fallback is False

    inner = CountingCatalog()
    inner.used_fallback = True
    assert CachedCourseCatalog(inner, FakeCache()).used_fallback is True


async def test_empty_results_are_not_cached():
    """A-3：空列表不写缓存（否则接口恢复后还会被空结果卡 300 秒）。"""
    inner = EmptyCatalog()
    cache = FakeCache()
    catalog = CachedCourseCatalog(inner, cache)

    await catalog.get_level1()
    await catalog.get_level1()

    assert inner.level1_calls == 2
    assert "course:level1" not in cache.data
