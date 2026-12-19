from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.qdrant import check_qdrant_health
from app.core.redis import check_redis_health
from app.schemas.health import DependencyStatus, HealthResponse, ReadinessResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness check",
)
def health_check() -> HealthResponse:
    """Return basic service liveness status without external dependency checks."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        deployment_mode=settings.DEPLOYMENT_MODE,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness check",
)
def readiness_check(response: Response) -> ReadinessResponse:
    """Verify connectivity to PostgreSQL, Redis, and Qdrant."""
    settings = get_settings()

    pg_ok, pg_err = check_database_health()
    redis_ok, redis_err = check_redis_health()
    qdrant_ok, qdrant_err = check_qdrant_health()

    dependencies = {
        "postgres": DependencyStatus(status="up" if pg_ok else "down", error=pg_err),
        "redis": DependencyStatus(status="up" if redis_ok else "down", error=redis_err),
        "qdrant": DependencyStatus(status="up" if qdrant_ok else "down", error=qdrant_err),
    }

    all_ready = pg_ok and redis_ok and qdrant_ok
    if not all_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if all_ready else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        deployment_mode=settings.DEPLOYMENT_MODE,
        dependencies=dependencies,
    )
