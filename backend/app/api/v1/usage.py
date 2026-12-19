from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.services.usage_service import UsageService

router = APIRouter(prefix="/usage", tags=["Usage & SaaS"])


class UsageSummaryResponse(BaseModel):
    """Organization usage summary and rate-limit configuration."""

    organization_id: str
    deployment_mode: str
    rate_limit_enabled: bool
    rate_limit_requests_per_minute: int
    total_events: int
    by_event_type: dict[str, int]


@router.get("", response_model=UsageSummaryResponse)
def get_usage_summary(
    ctx: AuthContext = Depends(require_permission(Permission.ORG_READ)),
    db: Session = Depends(get_db),
) -> UsageSummaryResponse:
    """Get tenant-scoped usage metrics and rate-limit quota status."""
    data = UsageService(db).get_summary(ctx.organization_id)
    return UsageSummaryResponse(**data)
