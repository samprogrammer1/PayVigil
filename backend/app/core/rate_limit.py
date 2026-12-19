import time
from collections import defaultdict
from threading import Lock

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class InMemoryRateLimiter:
    """Thread-safe fixed-window in-memory rate limiter fallback."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._buckets: dict[tuple[str, int], int] = defaultdict(int)

    def increment_and_check(
        self, key: str, limit: int, window_seconds: int = 60
    ) -> tuple[bool, int]:
        bucket = int(time.time() // window_seconds)
        with self._lock:
            self._buckets[(key, bucket)] += 1
            count = self._buckets[(key, bucket)]
        remaining = max(0, limit - count)
        return count <= limit, remaining


_memory_limiter = InMemoryRateLimiter()


def get_memory_limiter() -> InMemoryRateLimiter:
    """Return shared in-memory limiter (resettable in tests)."""
    return _memory_limiter


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-tenant / per-IP rate limiting middleware for SaaS deployments."""

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        if (
            not settings.is_rate_limit_enabled
            or request.url.path.endswith("/health")
            or request.url.path.endswith("/ready")
        ):
            return await call_next(request)

        tenant_key = (
            request.headers.get("X-Organization-Id")
            or request.headers.get("X-API-Key", "")[:16]
            or (request.client.host if request.client else "unknown")
        )
        limit = settings.RATE_LIMIT_REQUESTS_PER_MINUTE
        allowed, remaining = _memory_limiter.increment_and_check(
            tenant_key, limit=limit
        )

        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please retry later."},
                headers={
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
