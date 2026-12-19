import redis

from app.core.config import get_settings


def get_redis_client() -> redis.Redis:
    """Create a Redis client configured from application settings."""
    settings = get_settings()
    return redis.Redis.from_url(
        settings.redis_connection_url,
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )


def check_redis_health() -> tuple[bool, str | None]:
    """Verify Redis connectivity using PING."""
    try:
        client = get_redis_client()
        client.ping()
        return True, None
    except Exception as exc:
        return False, str(exc)
