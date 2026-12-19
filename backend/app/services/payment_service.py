import json
import uuid
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.gateways import get_gateway_adapter
from app.integrations.simulated_gateway import SimulatedGatewayAdapter
from app.models.payment import PaymentEvent, Transaction, WebhookDelivery
from app.repositories.payment_repository import PaymentRepository
from app.schemas.payment import (
    PaymentEventCreate,
    PaymentEventResponse,
    TransactionCreate,
    TransactionDetailResponse,
    TransactionListResponse,
    TransactionResponse,
    WebhookDeliveryResponse,
    WebhookIngestResponse,
    WebhookSimulateRequest,
)


class PaymentService:
    """Service for payment transactions, events, and webhook ingestion."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = PaymentRepository(db)
        self.simulated_adapter = SimulatedGatewayAdapter()

    def upsert_transaction(
        self, organization_id: uuid.UUID, payload: TransactionCreate
    ) -> TransactionResponse:
        existing = self.repo.get_transaction_by_external_id(
            organization_id, payload.transaction_id
        )
        if existing is not None:
            existing.gateway = payload.gateway.upper()
            if payload.gateway_reference is not None:
                existing.gateway_reference = payload.gateway_reference
            existing.gateway_status = payload.gateway_status.upper()
            existing.internal_status = payload.internal_status.upper()
            existing.amount = payload.amount
            existing.currency = payload.currency.upper()
            existing.refund_status = payload.refund_status.upper()
            if payload.metadata is not None:
                existing.metadata_json = payload.metadata
            self.db.commit()
            self.db.refresh(existing)
            return TransactionResponse.model_validate(existing)

        txn = self.repo.create_transaction(
            organization_id=organization_id,
            external_transaction_id=payload.transaction_id,
            gateway=payload.gateway,
            gateway_reference=payload.gateway_reference,
            gateway_status=payload.gateway_status,
            internal_status=payload.internal_status,
            amount=payload.amount,
            currency=payload.currency,
            refund_status=payload.refund_status,
            metadata_json=payload.metadata,
        )
        self.db.commit()
        self.db.refresh(txn)
        return TransactionResponse.model_validate(txn)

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
    ) -> TransactionListResponse:
        items, total = self.repo.list_transactions(
            organization_id=organization_id,
            gateway=gateway,
            gateway_status=gateway_status,
            internal_status=internal_status,
            mismatch_only=mismatch_only,
            search=search,
            limit=limit,
            offset=offset,
        )
        return TransactionListResponse(
            items=[TransactionResponse.model_validate(t) for t in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_transaction_detail(
        self, organization_id: uuid.UUID, identifier: str
    ) -> TransactionDetailResponse:
        txn = self.repo.get_transaction_detail(organization_id, identifier)
        if txn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found.",
            )
        return TransactionDetailResponse.model_validate(txn)

    def record_payment_event(
        self, organization_id: uuid.UUID, payload: PaymentEventCreate
    ) -> PaymentEventResponse:
        existing = self.repo.get_payment_event_by_event_id(
            organization_id, payload.event_id
        )
        if existing is not None:
            return PaymentEventResponse.model_validate(existing)

        txn = self.repo.get_transaction_by_external_id(
            organization_id, payload.transaction_id
        )
        event: PaymentEvent = self.repo.create_payment_event(
            organization_id=organization_id,
            transaction_id=txn.id if txn else None,
            external_transaction_id=payload.transaction_id,
            event_id=payload.event_id,
            event_type=payload.event_type,
            gateway=payload.gateway,
            gateway_status=payload.gateway_status,
            internal_status=payload.internal_status,
            payload_json=payload.payload,
            occurred_at=payload.occurred_at,
        )
        self.db.commit()
        self.db.refresh(event)
        return PaymentEventResponse.model_validate(event)

    def ingest_webhook(
        self,
        organization_id: uuid.UUID,
        raw_body: bytes,
        signature_header: str | None,
        gateway: str | None = None,
    ) -> WebhookIngestResponse:
        settings = get_settings()
        try:
            payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON webhook payload.",
            ) from exc

        adapter = get_gateway_adapter(gateway or payload.get("gateway"))
        normalized = adapter.normalize_event(payload)
        sig_valid = adapter.verify_signature(
            raw_body=raw_body,
            signature_header=signature_header,
            secret=settings.WEBHOOK_SIGNING_SECRET,
        )

        if not sig_valid:
            self.repo.create_webhook_delivery(
                organization_id=organization_id,
                transaction_id=None,
                external_transaction_id=normalized.external_transaction_id,
                gateway=normalized.gateway,
                event_id=normalized.event_id,
                event_type=normalized.event_type,
                signature_valid=False,
                processing_status="REJECTED",
                payload_json=payload,
                error_message="Invalid webhook signature.",
            )
            self.db.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook signature.",
            )

        # Duplicate event detection (idempotency)
        prior = self.repo.get_processed_webhook_by_event_id(
            organization_id=organization_id,
            gateway=normalized.gateway,
            event_id=normalized.event_id,
        )
        if prior is not None:
            dup = self.repo.create_webhook_delivery(
                organization_id=organization_id,
                transaction_id=prior.transaction_id,
                external_transaction_id=normalized.external_transaction_id,
                gateway=normalized.gateway,
                event_id=normalized.event_id,
                event_type=normalized.event_type,
                signature_valid=True,
                processing_status="DUPLICATE",
                payload_json=payload,
            )
            self.db.commit()
            self.db.refresh(dup)
            return WebhookIngestResponse(
                delivery_id=dup.id,
                event_id=dup.event_id,
                processing_status="DUPLICATE",
                duplicate=True,
                transaction_id=prior.transaction_id,
            )

        # Correlate to existing transaction or create if sufficient data exists
        txn: Transaction | None = None
        if normalized.external_transaction_id:
            txn = self.repo.get_transaction_by_external_id(
                organization_id, normalized.external_transaction_id
            )
            if txn is not None:
                if normalized.gateway_status:
                    txn.gateway_status = normalized.gateway_status
                    if normalized.gateway_status == "REFUNDED" or "refund" in normalized.event_type.lower():
                        txn.refund_status = "REFUNDED"
                if normalized.gateway_reference:
                    txn.gateway_reference = normalized.gateway_reference
            elif (
                normalized.amount is not None
                and normalized.currency is not None
            ):
                is_refund = (
                    normalized.gateway_status == "REFUNDED"
                    or "refund" in normalized.event_type.lower()
                )
                txn = self.repo.create_transaction(
                    organization_id=organization_id,
                    external_transaction_id=normalized.external_transaction_id,
                    gateway=normalized.gateway,
                    gateway_reference=normalized.gateway_reference,
                    gateway_status=normalized.gateway_status or "PENDING",
                    internal_status="PENDING",
                    amount=normalized.amount,
                    currency=normalized.currency,
                    refund_status="REFUNDED" if is_refund else "NONE",
                )

            if (
                self.repo.get_payment_event_by_event_id(
                    organization_id, normalized.event_id
                )
                is None
            ):
                self.repo.create_payment_event(
                    organization_id=organization_id,
                    transaction_id=txn.id if txn else None,
                    external_transaction_id=normalized.external_transaction_id,
                    event_id=normalized.event_id,
                    event_type=normalized.event_type,
                    gateway=normalized.gateway,
                    gateway_status=normalized.gateway_status,
                    internal_status=txn.internal_status if txn else None,
                    payload_json=payload,
                )

        delivery: WebhookDelivery = self.repo.create_webhook_delivery(
            organization_id=organization_id,
            transaction_id=txn.id if txn else None,
            external_transaction_id=normalized.external_transaction_id,
            gateway=normalized.gateway,
            event_id=normalized.event_id,
            event_type=normalized.event_type,
            signature_valid=True,
            processing_status="PROCESSED",
            payload_json=payload,
        )
        self.db.commit()
        self.db.refresh(delivery)
        return WebhookIngestResponse(
            delivery_id=delivery.id,
            event_id=delivery.event_id,
            processing_status="PROCESSED",
            duplicate=False,
            transaction_id=txn.id if txn else None,
        )

    def simulate_webhook(
        self, organization_id: uuid.UUID, request: WebhookSimulateRequest
    ) -> WebhookIngestResponse:
        """Generate a signed simulated gateway webhook and ingest it."""
        settings = get_settings()
        event_id = request.event_id or f"sim_evt_{uuid.uuid4().hex[:12]}"
        payload: dict[str, Any] = {
            "simulated": True,
            "event_id": event_id,
            "event_type": request.event_type,
            "gateway": request.gateway.upper(),
            "transaction_id": request.transaction_id,
            "gateway_status": request.gateway_status.upper(),
            "gateway_reference": (
                request.gateway_reference or f"SIMREF_{uuid.uuid4().hex[:8]}"
            ),
            "amount": str(request.amount or Decimal("100.00")),
            "currency": request.currency.upper(),
        }
        raw_bytes, signature = self.simulated_adapter.build_signed_payload(
            payload, settings.WEBHOOK_SIGNING_SECRET
        )
        return self.ingest_webhook(
            organization_id=organization_id,
            raw_body=raw_bytes,
            signature_header=signature,
        )

    def list_webhook_events(
        self,
        organization_id: uuid.UUID,
        gateway: str | None = None,
        processing_status: str | None = None,
        transaction_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WebhookDeliveryResponse]:
        items = self.repo.list_webhook_deliveries(
            organization_id=organization_id,
            gateway=gateway,
            processing_status=processing_status,
            external_transaction_id=transaction_id,
            limit=limit,
            offset=offset,
        )
        return [WebhookDeliveryResponse.model_validate(w) for w in items]

    def get_webhook_event(
        self, organization_id: uuid.UUID, identifier: str
    ) -> WebhookDeliveryResponse:
        item = self.repo.get_webhook_delivery(organization_id, identifier)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Webhook event not found.",
            )
        return WebhookDeliveryResponse.model_validate(item)
