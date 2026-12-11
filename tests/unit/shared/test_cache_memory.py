import asyncio
from unittest.mock import AsyncMock

import fakeredis.aioredis
import pytest
from redis.exceptions import ConnectionError

from shared.common.exception.errors import CacheError
from shared.infrastructure.cache.store import InMemoryCacheAdapter, RedisCacheAdapter, create_cache
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.memory.base import MemoryItem
from shared.infrastructure.memory.factory import create_memory
from shared.infrastructure.memory.redis import RedisMemoryAdapter
from shared.infrastructure.memory.store import InMemoryStore
from shared.infrastructure.redis.client import build_key, check_redis, create_redis


@pytest.fixture
async def redis():
    client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield client
    await client.aclose()


@pytest.mark.parametrize("backend", ["memory", "redis"])
async def test_cache_contract(backend, redis):
    s = Settings(_env_file=None)
    cache = (
        RedisCacheAdapter(redis, "shared_test", settings=s)
        if backend == "redis"
        else InMemoryCacheAdapter("shared_test", settings=s)
    )
    assert await cache.get("missing") is None
    assert not await cache.exists("missing")
    assert await cache.ttl("missing") == -2
    assert not await cache.expire("missing", 3)
    await cache.set("json", {"a": [1, True]})
    assert await cache.get("json") == {"a": [1, True]}
    assert await cache.exists("json")
    assert await cache.expire("json", 20)
    assert 18 <= await cache.ttl("json") <= 20
    assert await cache.delete("json")
    assert not await cache.delete("json")
    await cache.set("null", None)
    assert await cache.exists("null")
    await asyncio.gather(*(cache.increment("count") for _ in range(20)))
    assert await cache.get("count") == 20
    await cache.set("bad", "text")
    with pytest.raises(CacheError):
        await cache.increment("bad")
    with pytest.raises(ValueError):
        await cache.set("badttl", 1, ttl=0)


async def test_memory_cache_ttl_capacity_and_copy():
    now = [0]
    cache = InMemoryCacheAdapter(clock=lambda: now[0], max_entries=1)
    await cache.set("a", {})
    await cache.set("b", {"x": 1}, ttl=2)
    assert not await cache.exists("a")
    value = await cache.get("b")
    value["x"] = 2
    assert await cache.get("b") == {"x": 1}
    now[0] = 3
    assert await cache.get("b") is None


@pytest.mark.parametrize("backend", ["memory", "redis"])
async def test_memory_contract(backend, redis):
    memory = (
        RedisMemoryAdapter(redis, module="shared_test", max_messages=2)
        if backend == "redis"
        else InMemoryStore(max_messages=2)
    )
    items = [MemoryItem(str(i), "text" + str(i), metadata={"role": "user"}) for i in range(3)]
    await memory.add_messages("a", items[:2])
    await memory.add("a", items[2])
    assert [i.key for i in await memory.get_messages("a")] == ["1", "2"]
    assert [i.key for i in await memory.recent("a", 1)] == ["2"]
    assert await memory.get_messages("b") == []
    assert await memory.search("a", "text1") == [items[1]]
    assert await memory.search("a", "", top_k=0) == []
    await memory.clear("a")
    assert await memory.get_messages("a") == []


async def test_memory_expiry_and_capacity():
    now = [0]
    memory = InMemoryStore(clock=lambda: now[0], max_sessions=1, ttl=2)
    await memory.add("a", MemoryItem("1", "one"))
    await memory.add("b", MemoryItem("2", "two"))
    assert await memory.get_messages("a") == []
    now[0] = 3
    assert await memory.get_messages("b") == []


async def test_redis_ttl_and_namespace(redis):
    s = Settings(_env_file=None)
    a, b = (
        RedisCacheAdapter(redis, "sales", settings=s),
        RedisCacheAdapter(redis, "teaching", settings=s),
    )
    await a.set("same", 1)
    await b.set("same", 2)
    assert await a.get("same") == 1
    assert await b.get("same") == 2
    memory = RedisMemoryAdapter(redis, module="shared_test", ttl=20, max_messages=4, settings=s)
    await asyncio.gather(*(memory.add("conv:1", MemoryItem(str(i), str(i))) for i in range(10)))
    assert len(await memory.get_messages("conv:1")) == 4
    key = build_key("shared_test", "memory", "conv:1", settings=s)
    assert 18 <= await redis.ttl(key) <= 20
    assert "conv%3A1" in key
    # Deterministically expire via an already elapsed deadline, no wall-clock sleeps.
    await redis.pexpireat(key, 1)
    assert await memory.get_messages("conv:1") == []


async def test_redis_failure_and_disabled():
    broken = AsyncMock()
    broken.get.side_effect = ConnectionError("private connection string")
    broken.ping.side_effect = ConnectionError("private")
    broken.delete.side_effect = ConnectionError("private")
    with pytest.raises(CacheError):
        await RedisCacheAdapter(broken).get("x")
    with pytest.raises(CacheError):
        await RedisMemoryAdapter(broken).clear("x")
    assert not await check_redis(broken)
    s = Settings(_env_file=None)
    assert create_redis(s) is None
    assert await check_redis(None)
    assert isinstance(create_cache(s), InMemoryCacheAdapter)
    assert isinstance(create_memory(s), InMemoryStore)
