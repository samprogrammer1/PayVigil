import uuid
from typing import Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.schemas.reconciliation import (
    ReconciliationExceptionReviewRequest,
    ReconciliationItemResponse,
    ReconciliationRunDetailResponse,
    ReconciliationRunResponse,
)
from app.services.reconciliation_service import ReconciliationService
from app.workers.jobs import get_job_state, run_reconciliation_job, set_job_state

router = APIRouter(prefix="/reconciliation", tags=["Reconciliation"])


@router.post(
    "/upload",
    response_model=ReconciliationRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_settlement_csv(
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(
        require_permission(Permission.RECONCILIATION_WRITE)
    ),
    db: Session = Depends(get_db),
) -> ReconciliationRunDetailResponse:
    """Upload a gateway settlement CSV and run deterministic reconciliation."""
    raw_bytes = await file.read()
    actor_id = ctx.user.id if ctx.user else None
    return ReconciliationService(db).upload_and_reconcile(
        organization_id=ctx.organization_id,
        actor_user_id=actor_id,
        actor_api_key_id=ctx.api_key_id,
        filename=file.filename or "settlement.csv",
        raw_bytes=raw_bytes,
    )


@router.post(
    "/upload-async",
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_settlement_csv_async(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(
        require_permission(Permission.RECONCILIATION_WRITE)
    ),
) -> dict[str, Any]:
    """Queue a large settlement CSV for background deterministic reconciliation."""
    raw_bytes = await file.read()
    filename = file.filename or "settlement.csv"
    job_id = uuid.uuid4().hex
    actor_id = ctx.user.id if ctx.user else None
    set_job_state(
        job_id,
        ctx.organization_id,
        {"status": "QUEUED", "filename": filename},
    )
    background_tasks.add_task(
        run_reconciliation_job,
        job_id,
        ctx.organization_id,
        actor_id,
        ctx.api_key_id,
        filename,
        raw_bytes,
    )
    return {"job_id": job_id, "status": "QUEUED", "filename": filename}


@router.get("/jobs/{job_id}")
def get_reconciliation_job_status(
    job_id: str,
    ctx: AuthContext = Depends(
        require_permission(Permission.RECONCILIATION_READ)
    ),
) -> dict[str, Any]:
    """Check the status of an async CSV reconciliation job."""
    state = get_job_state(job_id, ctx.organization_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reconciliation job not found.",
        )
    return state


@router.get("", response_model=list[ReconciliationRunResponse])
def list_reconciliation_runs(
    ctx: AuthContext = Depends(
        require_permission(Permission.RECONCILIATION_READ)
    ),
    db: Session = Depends(get_db),
) -> list[ReconciliationRunResponse]:
    """List reconciliation runs for the current organization."""
    return ReconciliationService(db).list_runs(ctx.organization_id)


@router.get("/{run_id}", response_model=ReconciliationRunDetailResponse)
def get_reconciliation_run(
    run_id: uuid.UUID,
    ctx: AuthContext = Depends(
        require_permission(Permission.RECONCILIATION_READ)
    ),
    db: Session = Depends(get_db),
) -> ReconciliationRunDetailResponse:
    """Get details and items for a reconciliation run."""
    return ReconciliationService(db).get_run(ctx.organization_id, run_id)


@router.get(
    "/{run_id}/exceptions",
    response_model=list[ReconciliationItemResponse],
)
def get_reconciliation_exceptions(
    run_id: uuid.UUID,
    ctx: AuthContext = Depends(
        require_permission(Permission.RECONCILIATION_READ)
    ),
    db: Session = Depends(get_db),
) -> list[ReconciliationItemResponse]:
    """List non-matched exception items for a reconciliation run."""
    return ReconciliationService(db).list_exceptions(
        ctx.organization_id, run_id
    )


@router.post(
    "/{run_id}/exceptions/{item_id}/review",
    response_model=ReconciliationItemResponse,
)
def review_reconciliation_exception(
    run_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ReconciliationExceptionReviewRequest,
    ctx: AuthContext = Depends(
        require_permission(Permission.RECONCILIATION_WRITE)
    ),
    db: Session = Depends(get_db),
) -> ReconciliationItemResponse:
    """Resolve or ignore a reconciliation exception with audit logging."""
    actor_id = ctx.user.id if ctx.user else None
    return ReconciliationService(db).review_exception(
        organization_id=ctx.organization_id,
        run_id=run_id,
        item_id=item_id,
        actor_user_id=actor_id,
        payload=payload,
    )
