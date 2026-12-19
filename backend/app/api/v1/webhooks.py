from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, require_permission
from app.core.database import get_db
from app.core.rbac import Permission
from app.schemas.payment import (
    WebhookDeliveryResponse,
    WebhookIngestResponse,
    WebhookSimulateRequest,
)
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("/ingest", response_model=WebhookIngestResponse)
async def ingest_webhook(
    request: Request,
    gateway: str | None = Query(default=None),
    x_webhook_signature: str | None = Header(
        default=None, alias="X-Webhook-Signature"
    ),
    x_razorpay_signature: str | None = Header(
        default=None, alias="X-Razorpay-Signature"
    ),
    stripe_signature: str | None = Header(
        default=None, alias="Stripe-Signature"
    ),
    ctx: AuthContext = Depends(require_permission(Permission.WEBHOOK_WRITE)),
    db: Session = Depends(get_db),
) -> WebhookIngestResponse:
    """Ingest a signed gateway webhook (PayU, Razorpay, Stripe, or Simulated)."""
    raw_body = await request.body()
    sig = x_webhook_signature or x_razorpay_signature or stripe_signature
    return PaymentService(db).ingest_webhook(
        organization_id=ctx.organization_id,
        raw_body=raw_body,
        signature_header=sig,
        gateway=gateway,
    )


@router.post("/simulate", response_model=WebhookIngestResponse)
def simulate_webhook(
    payload: WebhookSimulateRequest,
    ctx: AuthContext = Depends(require_permission(Permission.WEBHOOK_WRITE)),
    db: Session = Depends(get_db),
) -> WebhookIngestResponse:
    """Generate and ingest a simulated gateway webhook (for dev/testing only)."""
    return PaymentService(db).simulate_webhook(ctx.organization_id, payload)


@router.get("/events", response_model=list[WebhookDeliveryResponse])
def list_webhook_events(
    gateway: str | None = None,
    processing_status: str | None = None,
    transaction_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: AuthContext = Depends(require_permission(Permission.WEBHOOK_READ)),
    db: Session = Depends(get_db),
) -> list[WebhookDeliveryResponse]:
    """List webhook deliveries for the current organization."""
    return PaymentService(db).list_webhook_events(
        organization_id=ctx.organization_id,
        gateway=gateway,
        processing_status=processing_status,
        transaction_id=transaction_id,
        limit=limit,
        offset=offset,
    )


@router.get("/events/{event_id}", response_model=WebhookDeliveryResponse)
def get_webhook_event(
    event_id: str,
    ctx: AuthContext = Depends(require_permission(Permission.WEBHOOK_READ)),
    db: Session = Depends(get_db),
) -> WebhookDeliveryResponse:
    """Get a single webhook delivery by UUID or event_id."""
    return PaymentService(db).get_webhook_event(ctx.organization_id, event_id)
