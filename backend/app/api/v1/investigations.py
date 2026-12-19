import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.schemas.investigation import (
    InvestigationCreateRequest,
    InvestigationReportResponse,
    InvestigationReviewRequest,
)
from app.services.investigation_service import InvestigationService

router = APIRouter(prefix="/ai/investigations", tags=["AI Investigations"])


@router.post(
    "",
    response_model=InvestigationReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_investigation(
    payload: InvestigationCreateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> InvestigationReportResponse:
    """Run a LangGraph evidence-based investigation and persist the report."""
    actor_id = ctx.user.id if ctx.user else None
    return InvestigationService(db).run_investigation(
        organization_id=ctx.organization_id,
        role_name=ctx.role_name,
        actor_user_id=actor_id,
        payload=payload,
    )


@router.get("", response_model=list[InvestigationReportResponse])
def list_investigations(
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> list[InvestigationReportResponse]:
    """List investigation reports for the current organization."""
    return InvestigationService(db).list_investigations(ctx.organization_id)


@router.get("/{investigation_id}", response_model=InvestigationReportResponse)
def get_investigation(
    investigation_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> InvestigationReportResponse:
    """Retrieve a specific investigation report."""
    return InvestigationService(db).get_investigation(
        ctx.organization_id, investigation_id
    )


@router.post(
    "/{investigation_id}/review",
    response_model=InvestigationReportResponse,
)
def review_investigation(
    investigation_id: uuid.UUID,
    payload: InvestigationReviewRequest,
    ctx: AuthContext = Depends(require_permission(Permission.AI_INVESTIGATE)),
    db: Session = Depends(get_db),
) -> InvestigationReportResponse:
    """Record human review approval or rejection for an investigation report."""
    reviewer_id = ctx.user.id if ctx.user else None
    return InvestigationService(db).review_investigation(
        organization_id=ctx.organization_id,
        investigation_id=investigation_id,
        reviewer_user_id=reviewer_id,
        payload=payload,
    )
