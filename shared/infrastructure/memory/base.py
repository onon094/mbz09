"""记忆端口定义。"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Protocol, runtime_checkable


@dataclass
class MemoryItem:
    key: str
    content: str
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@runtime_checkable
class MemoryStore(Protocol):
    async def add(self, namespace: str, item: MemoryItem) -> None: ...

    async def search(self, namespace: str, query: str, top_k: int = 5) -> list[MemoryItem]: ...

    async def clear(self, namespace: str) -> None: ...


@runtime_checkable
class MemoryPort(MemoryStore, Protocol):
    async def get_messages(self, namespace: str) -> list[MemoryItem]: ...

    async def add_messages(self, namespace: str, items: list[MemoryItem]) -> None: ...

    async def recent(self, namespace: str, limit: int) -> list[MemoryItem]: ...
