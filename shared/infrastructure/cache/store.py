"""JSON cache adapters; TTL -2 means missing, -1 means no expiration."""

import math
import time
from collections import OrderedDict
from threading import RLock

from redis.exceptions import RedisError

from shared.common.exception.errors import CacheError
from shared.common.util.data import json_dumps, json_loads
from shared.infrastructure.redis.client import build_key, require_redis


def valid_ttl(value):
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError("TTL must be a positive integer")
    return value


class InMemoryCacheAdapter:
    def __init__(
        self,
        module="shared",
        *,
        default_ttl=300,
        max_entries=10000,
        clock=time.monotonic,
        settings=None,
    ):
        self.module, self.settings = module, settings
        self.default_ttl, self.max_entries, self.clock = default_ttl, max_entries, clock
        if max_entries < 1:
            raise ValueError("max_entries must be positive")
        self._data = OrderedDict()
        self._lock = RLock()

    def _key(self, key):
        return build_key(self.module, "cache", key, settings=self.settings)

    def _prune(self):
        now = self.clock()
        for key in list(self._data):
            if self._data[key][1] <= now:
                del self._data[key]

    async def get(self, key):
        with self._lock:
            self._prune()
            entry = self._data.get(self._key(key))
            return json_loads(entry[0]) if entry else None

    async def set(self, key, value, ttl=None):
        encoded = json_dumps(value)
        seconds = valid_ttl(self.default_ttl if ttl is None else ttl)
        with self._lock:
            self._prune()
            name = self._key(key)
            self._data[name] = (encoded, self.clock() + seconds)
            self._data.move_to_end(name)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)

    async def delete(self, key):
        with self._lock:
            self._prune()
            return self._data.pop(self._key(key), None) is not None

    async def exists(self, key):
        with self._lock:
            self._prune()
            return self._key(key) in self._data

    async def ttl(self, key):
        with self._lock:
            self._prune()
            entry = self._data.get(self._key(key))
            return max(0, math.floor(entry[1] - self.clock())) if entry else -2

    async def expire(self, key, seconds):
        valid_ttl(seconds)
        with self._lock:
            self._prune()
            name = self._key(key)
            if name not in self._data:
                return False
            self._data[name] = (self._data[name][0], self.clock() + seconds)
            return True

    async def increment(self, key, amount=1):
        if not isinstance(amount, int) or isinstance(amount, bool):
            raise ValueError("Increment amount must be integer")
        with self._lock:
            self._prune()
            name = self._key(key)
            entry = self._data.get(name)
            current = json_loads(entry[0]) if entry else 0
            if not isinstance(current, int) or isinstance(current, bool):
                raise CacheError("缓存值不是整数")
            value = current + amount
            # Match Redis signed 64-bit counters.
            if not -(2**63) <= value < 2**63:
                raise CacheError("缓存计数超出范围")
            self._data[name] = (str(value), entry[1] if entry else self.clock() + self.default_ttl)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)
            return value


class RedisCacheAdapter:
    def __init__(self, client, module="shared", *, default_ttl=300, settings=None):
        self.client = require_redis(client)
        self.module, self.default_ttl, self.settings = module, default_ttl, settings

    def _key(self, key):
        return build_key(self.module, "cache", key, settings=self.settings)

    async def _call(self, method, *args, **kwargs):
        try:
            return await getattr(self.client, method)(*args, **kwargs)
        except (RedisError, OSError) as exc:
            raise CacheError() from exc

    async def get(self, key):
        value = await self._call("get", self._key(key))
        try:
            return json_loads(value) if value is not None else None
        except (ValueError, TypeError) as exc:
            raise CacheError("缓存内容格式无效") from exc

    async def set(self, key, value, ttl=None):
        await self._call(
            "set",
            self._key(key),
            json_dumps(value),
            ex=valid_ttl(self.default_ttl if ttl is None else ttl),
        )

    async def delete(self, key):
        return bool(await self._call("delete", self._key(key)))

    async def exists(self, key):
        return bool(await self._call("exists", self._key(key)))

    async def ttl(self, key):
        return await self._call("ttl", self._key(key))

    async def expire(self, key, seconds):
        return bool(await self._call("expire", self._key(key), valid_ttl(seconds)))

    async def increment(self, key, amount=1):
        if not isinstance(amount, int) or isinstance(amount, bool):
            raise ValueError("Increment amount must be integer")
        script = """
        local existed = redis.call('EXISTS', KEYS[1])
        local result = redis.call('INCRBY', KEYS[1], ARGV[1])
        if existed == 0 then redis.call('EXPIRE', KEYS[1], ARGV[2]) end
        return result
        """
        return await self._call("eval", script, 1, self._key(key), amount, self.default_ttl)


def create_cache(settings, client=None, *, module="shared"):
    cls = RedisCacheAdapter if settings.cache_backend == "redis" else InMemoryCacheAdapter
    kwargs = dict(module=module, default_ttl=settings.cache_default_ttl, settings=settings)
    if cls is RedisCacheAdapter:
        return cls(client, **kwargs)
    return cls(max_entries=settings.cache_max_entries, **kwargs)
