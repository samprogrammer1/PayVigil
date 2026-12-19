from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness probe response schema."""

    status: Literal["ok"]
    service: str
    version: str
    deployment_mode: Literal["self_hosted", "saas"]


class DependencyStatus(BaseModel):
    """Health status for an individual infrastructure dependency."""

    status: Literal["up", "down"]
    error: str | None = None


class ReadinessResponse(BaseModel):
    """Readiness probe response schema."""

    status: Literal["ready", "degraded"]
    service: str
    version: str
    deployment_mode: Literal["self_hosted", "saas"]
    dependencies: dict[str, DependencyStatus]
