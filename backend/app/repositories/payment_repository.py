import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.base import utc_now
from app.models.payment import PaymentEvent, Transaction, WebhookDelivery


class PaymentRepository:
    """Tenant-scoped data access layer for transactions, events, and webhooks."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_transaction_by_external_id(
        self, organization_id: uuid.UUID, external_transaction_id: str
    ) -> Transaction | None:
        stmt = select(Transaction).where(
            Transaction.organization_id == organization_id,
            Transaction.external_transaction_id == external_transaction_id,
        )
        return self.db.scalar(stmt)

    def get_transaction_detail(
        self, organization_id: uuid.UUID, identifier: str
    ) -> Transaction | None:
        """Look up transaction by UUID or external_transaction_id within org."""
        conditions = [Transaction.external_transaction_id == identifier]
        try:
            parsed_uuid = uuid.UUID(identifier)
            conditions.append(Transaction.id == parsed_uuid)
        except ValueError:
            pass

        stmt = (
            select(Transaction)
            .options(
                selectinload(Transaction.events),
                selectinload(Transaction.webhook_deliveries),
            )
            .where(
                Transaction.organization_id == organization_id,
                or_(*conditions),
            )
        )
        return self.db.scalar(stmt)

    def list_transactions(
        self,
        organization_id: uuid.UUID,
        gateway: str | None = None,
        gateway_status: str | None = None,
        internal_status: str | None = None,
        mismatch_only: bool = False,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Transaction], int]:
        filters = [Transaction.organization_id == organization_id]
        if gateway:
            filters.append(Transaction.gateway == gateway.upper())
        if gateway_status:
            filters.append(Transaction.gateway_status == gateway_status.upper())
        if internal_status:
            filters.append(
                Transaction.internal_status == internal_status.upper()
            )
        if mismatch_only:
            filters.append(
                Transaction.gateway_status != Transaction.internal_status
            )
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Transaction.external_transaction_id.ilike(pattern),
                    Transaction.gateway_reference.ilike(pattern),
                )
            )

        total = (
            self.db.scalar(
                select(func.count()).select_from(Transaction).where(*filters)
            )
            or 0
        )
        stmt = (
            select(Transaction)
            .where(*filters)
            .order_by(Transaction.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(stmt).all()), total

    def create_transaction(
        self,
        organization_id: uuid.UUID,
        external_transaction_id: str,
        gateway: str,
        gateway_reference: str | None,
        gateway_status: str,
        internal_status: str,
        amount: Decimal,
        currency: str,
        refund_status: str = "NONE",
        metadata_json: dict[str, Any] | None = None,
    ) -> Transaction:
        txn = Transaction(
            organization_id=organization_id,
            external_transaction_id=external_transaction_id,
            gateway=gateway.upper(),
            gateway_reference=gateway_reference,
            gateway_status=gateway_status.upper(),
            internal_status=internal_status.upper(),
            amount=amount,
            currency=currency.upper(),
            refund_status=refund_status.upper(),
            metadata_json=metadata_json,
        )
        self.db.add(txn)
        self.db.flush()
        return txn

    def get_payment_event_by_event_id(
        self, organization_id: uuid.UUID, event_id: str
    ) -> PaymentEvent | None:
        stmt = select(PaymentEvent).where(
            PaymentEvent.organization_id == organization_id,
            PaymentEvent.event_id == event_id,
        )
        return self.db.scalar(stmt)

    def create_payment_event(
        self,
        organization_id: uuid.UUID,
        transaction_id: uuid.UUID | None,
        external_transaction_id: str,
        event_id: str,
        event_type: str,
        gateway: str,
        gateway_status: str | None,
        internal_status: str | None,
        payload_json: dict[str, Any],
        occurred_at: datetime | None = None,
    ) -> PaymentEvent:
        event = PaymentEvent(
            organization_id=organization_id,
            transaction_id=transaction_id,
            external_transaction_id=external_transaction_id,
            event_id=event_id,
            event_type=event_type,
            gateway=gateway.upper(),
            gateway_status=gateway_status.upper() if gateway_status else None,
            internal_status=(
                internal_status.upper() if internal_status else None
            ),
            payload_json=payload_json,
            occurred_at=occurred_at or utc_now(),
        )
        self.db.add(event)
        self.db.flush()
        return event

    def get_processed_webhook_by_event_id(
        self, organization_id: uuid.UUID, gateway: str, event_id: str
    ) -> WebhookDelivery | None:
        stmt = select(WebhookDelivery).where(
            WebhookDelivery.organization_id == organization_id,
            WebhookDelivery.gateway == gateway.upper(),
            WebhookDelivery.event_id == event_id,
            WebhookDelivery.processing_status == "PROCESSED",
        )
        return self.db.scalar(stmt)

    def create_webhook_delivery(
        self,
        organization_id: uuid.UUID,
        transaction_id: uuid.UUID | None,
        external_transaction_id: str | None,
        gateway: str,
        event_id: str,
        event_type: str,
        signature_valid: bool,
        processing_status: str,
        payload_json: dict[str, Any],
        error_message: str | None = None,
    ) -> WebhookDelivery:
        delivery = WebhookDelivery(
            organization_id=organization_id,
            transaction_id=transaction_id,
            external_transaction_id=external_transaction_id,
            gateway=gateway.upper(),
            event_id=event_id,
            event_type=event_type,
            signature_valid=signature_valid,
            processing_status=processing_status,
            error_message=error_message,
            payload_json=payload_json,
        )
        self.db.add(delivery)
        self.db.flush()
        return delivery

    def list_webhook_deliveries(
        self,
        organization_id: uuid.UUID,
        gateway: str | None = None,
        processing_status: str | None = None,
        external_transaction_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WebhookDelivery]:
        filters = [WebhookDelivery.organization_id == organization_id]
        if gateway:
            filters.append(WebhookDelivery.gateway == gateway.upper())
        if processing_status:
            filters.append(
                WebhookDelivery.processing_status == processing_status.upper()
            )
        if external_transaction_id:
            filters.append(
                WebhookDelivery.external_transaction_id
                == external_transaction_id
            )
        stmt = (
            select(WebhookDelivery)
            .where(*filters)
            .order_by(WebhookDelivery.received_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(stmt).all())

    def get_webhook_delivery(
        self, organization_id: uuid.UUID, identifier: str
    ) -> WebhookDelivery | None:
        conditions = [WebhookDelivery.event_id == identifier]
        try:
            conditions.append(WebhookDelivery.id == uuid.UUID(identifier))
        except ValueError:
            pass
        stmt = (
            select(WebhookDelivery)
            .where(
                WebhookDelivery.organization_id == organization_id,
                or_(*conditions),
            )
            .order_by(WebhookDelivery.received_at.desc())
        )
        return self.db.scalar(stmt)
