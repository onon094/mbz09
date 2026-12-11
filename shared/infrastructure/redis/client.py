"""Optional async Redis pool; no global flush operations."""

from urllib.parse import quote

from redis.asyncio import Redis
from redis.exceptions import RedisError

from shared.common.exception.errors import CacheError
from shared.infrastructure.config.settings import Settings, get_settings


def build_key(
    module: str, resource: str, resource_id: str, *, settings: Settings | None = None
) -> str:
    s = settings or get_settings()
    if not module or not resource or not resource_id:
        raise ValueError("Key components must be non-empty")
    return ":".join(
        quote(str(p), safe="")
        for p in (s.redis_key_prefix, s.app_env, module, resource, resource_id)
    )


def create_redis(settings: Settings) -> Redis | None:
    if not settings.redis_enabled:
        return None
    return Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=settings.redis_connect_timeout,
        socket_timeout=settings.redis_socket_timeout,
        health_check_interval=30,
        max_connections=50,
    )


async def check_redis(client: Redis | None) -> bool:
    if client is None:
        return True
    try:
        return bool(await client.ping())
    except (RedisError, OSError):
        return False


def require_redis(client):
    if client is None:
        raise CacheError("Redis 未启用")
    return client
