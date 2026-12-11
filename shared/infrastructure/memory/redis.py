"""Atomic list append, trim and TTL in a single MULTI/EXEC transaction."""

from dataclasses import asdict
from datetime import datetime

from redis.exceptions import RedisError

from shared.common.exception.errors import CacheError
from shared.common.util.data import json_dumps, json_loads
from shared.infrastructure.memory.base import MemoryItem
from shared.infrastructure.redis.client import build_key, require_redis


class RedisMemoryAdapter:
    def __init__(self, client, *, module="shared", max_messages=50, ttl=1800, settings=None):
        self.client = require_redis(client)
        self.module, self.max_messages, self.ttl, self.settings = (
            module,
            max_messages,
            ttl,
            settings,
        )
        if min(max_messages, ttl) < 1:
            raise ValueError("Memory limits must be positive")

    def _key(self, namespace):
        return build_key(self.module, "memory", namespace, settings=self.settings)

    async def add(self, namespace: str, item: MemoryItem) -> None:
        await self.add_messages(namespace, [item])

    async def add_messages(self, namespace: str, items: list[MemoryItem]) -> None:
        if not items:
            return
        key = self._key(namespace)
        values = [json_dumps(asdict(item)) for item in items]
        try:
            async with self.client.pipeline(transaction=True) as pipe:
                pipe.rpush(key, *values)
                pipe.ltrim(key, -self.max_messages, -1)
                pipe.expire(key, self.ttl)
                await pipe.execute()
        except (RedisError, OSError) as exc:
            raise CacheError() from exc

    async def get_messages(self, namespace: str) -> list[MemoryItem]:
        try:
            values = await self.client.lrange(self._key(namespace), 0, -1)
            result = []
            for value in values:
                data = json_loads(value)
                data["created_at"] = datetime.fromisoformat(
                    data["created_at"].replace("Z", "+00:00")
                )
                result.append(MemoryItem(**data))
            return result
        except (RedisError, OSError, ValueError, TypeError, KeyError) as exc:
            raise CacheError() from exc

    async def recent(self, namespace: str, limit: int) -> list[MemoryItem]:
        if limit < 0:
            raise ValueError("limit must be non-negative")
        return (await self.get_messages(namespace))[-limit:] if limit else []

    async def search(self, namespace: str, query: str, top_k: int = 5) -> list[MemoryItem]:
        if top_k < 0:
            raise ValueError("top_k must be non-negative")
        items = await self.get_messages(namespace)
        if not top_k:
            return []
        return [i for i in items if query in i.content][:top_k] if query else items[-top_k:]

    async def clear(self, namespace: str) -> None:
        try:
            await self.client.delete(self._key(namespace))
        except (RedisError, OSError) as exc:
            raise CacheError() from exc
