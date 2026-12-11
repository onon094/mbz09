"""Bounded, thread-safe short-term memory; search remains literal substring matching."""

import time
from collections import OrderedDict
from copy import deepcopy
from threading import RLock

from shared.infrastructure.memory.base import MemoryItem


class InMemoryStore:
    def __init__(self, *, max_messages=50, ttl=1800, max_sessions=10000, clock=time.monotonic):
        if min(max_messages, ttl, max_sessions) < 1:
            raise ValueError("Memory limits must be positive")
        self.max_messages, self.ttl, self.max_sessions = max_messages, ttl, max_sessions
        self.clock = clock
        self._data = OrderedDict()
        self._lock = RLock()

    def _prune(self):
        for key in list(self._data):
            if self._data[key][1] <= self.clock():
                del self._data[key]

    async def add(self, namespace: str, item: MemoryItem) -> None:
        await self.add_messages(namespace, [item])

    async def add_messages(self, namespace: str, items: list[MemoryItem]) -> None:
        if not namespace:
            raise ValueError("Memory namespace must not be empty")
        if not items:
            return
        with self._lock:
            self._prune()
            history = self._data.get(namespace, ([], 0))[0]
            history = (history + deepcopy(items))[-self.max_messages :]
            self._data[namespace] = (history, self.clock() + self.ttl)
            self._data.move_to_end(namespace)
            while len(self._data) > self.max_sessions:
                self._data.popitem(last=False)

    async def get_messages(self, namespace: str) -> list[MemoryItem]:
        with self._lock:
            self._prune()
            return deepcopy(self._data.get(namespace, ([], 0))[0])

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
        with self._lock:
            self._data.pop(namespace, None)


InMemoryMemoryAdapter = InMemoryStore
