from shared.infrastructure.memory.redis import RedisMemoryAdapter
from shared.infrastructure.memory.store import InMemoryStore


def create_memory(settings, client=None, *, module="shared"):
    if settings.memory_backend == "redis":
        return RedisMemoryAdapter(
            client,
            module=module,
            max_messages=settings.memory_max_messages,
            ttl=settings.memory_ttl,
            settings=settings,
        )
    return InMemoryStore(
        max_messages=settings.memory_max_messages,
        ttl=settings.memory_ttl,
        max_sessions=settings.memory_max_sessions,
    )
