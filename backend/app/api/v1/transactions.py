from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.schemas.payment import (
    PaymentEventCreate,
    PaymentEventResponse,
    TransactionCreate,
    TransactionDetailResponse,
    TransactionListResponse,
    TransactionResponse,
)
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("", response_model=TransactionListResponse)
def list_transactions(
    gateway: str | None = None,
    gateway_status: str | None = None,
    internal_status: str | None = None,
    mismatch_only: bool = False,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: AuthContext = Depends(require_permission(Permission.TRANSACTION_READ)),
    db: Session = Depends(get_db),
) -> TransactionListResponse:
    """List transactions for the current organization with optional filters."""
    return PaymentService(db).list_transactions(
        organization_id=ctx.organization_id,
        gateway=gateway,
        gateway_status=gateway_status,
        internal_status=internal_status,
        mismatch_only=mismatch_only,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/{transaction_id}", response_model=TransactionDetailResponse)
def get_transaction(
    transaction_id: str,
    ctx: AuthContext = Depends(require_permission(Permission.TRANSACTION_READ)),
    db: Session = Depends(get_db),
) -> TransactionDetailResponse:
    """Get transaction details, events, and webhook deliveries by UUID or external ID."""
    return PaymentService(db).get_transaction_detail(
        organization_id=ctx.organization_id,
        identifier=transaction_id,
    )


@router.post(
    "",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
def upsert_transaction(
    payload: TransactionCreate,
    ctx: AuthContext = Depends(
        require_permission(Permission.TRANSACTION_WRITE)
    ),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    """Create or idempotently update a payment transaction."""
    return PaymentService(db).upsert_transaction(ctx.organization_id, payload)


@router.post(
    "/events",
    response_model=PaymentEventResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_payment_event(
    payload: PaymentEventCreate,
    ctx: AuthContext = Depends(
        require_permission(Permission.TRANSACTION_WRITE)
    ),
    db: Session = Depends(get_db),
) -> PaymentEventResponse:
    """Record an idempotent payment lifecycle event."""
    return PaymentService(db).record_payment_event(
        ctx.organization_id, payload
    )
