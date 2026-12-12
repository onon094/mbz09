"""基于 shared CachePort 的 L0 精确问答缓存适配器。"""

from contexts.teaching_assistant.domain.models import CachedAnswer
from shared.infrastructure.cache.base import CachePort


class SharedExactCacheAdapter:
    """复用 shared CachePort（支持内存与 Redis 后端），统一 JSON 序列化。"""

    def __init__(self, cache: CachePort) -> None:
        self._cache = cache

    async def get_answer(self, key: str) -> CachedAnswer | None:
        raw = await self._cache.get(key)
        if not isinstance(raw, dict):
            return None
        try:
            return CachedAnswer.from_dict(raw)
        except Exception:
            return None

    async def set_answer(
        self,
        key: str,
        value: CachedAnswer,
        *,
        ttl_seconds: int,
    ) -> None:
        await self._cache.set(key, value.to_dict(), ttl=ttl_seconds)
