import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TransactionCreate(BaseModel):
    """Create or idempotently update a tracked payment transaction."""

    transaction_id: str = Field(min_length=1, max_length=128)
    gateway: str = Field(min_length=1, max_length=64)
    gateway_reference: str | None = Field(default=None, max_length=128)
    gateway_status: str = Field(min_length=1, max_length=32)
    internal_status: str = Field(min_length=1, max_length=32)
    amount: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    refund_status: str = Field(default="NONE", max_length=32)
    metadata: dict[str, Any] | None = None


class PaymentEventCreate(BaseModel):
    """Record an idempotent payment lifecycle event."""

    event_id: str = Field(min_length=1, max_length=128)
    transaction_id: str = Field(min_length=1, max_length=128)
    event_type: str = Field(min_length=1, max_length=64)
    gateway: str = Field(min_length=1, max_length=64)
    gateway_status: str | None = Field(default=None, max_length=32)
    internal_status: str | None = Field(default=None, max_length=32)
    payload: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime | None = None


class PaymentEventResponse(BaseModel):
    """Payment event response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    transaction_id: uuid.UUID | None
    external_transaction_id: str
    event_id: str
    event_type: str
    gateway: str
    gateway_status: str | None
    internal_status: str | None
    payload_json: dict[str, Any]
    occurred_at: datetime
    created_at: datetime


class WebhookDeliveryResponse(BaseModel):
    """Webhook delivery monitoring response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    transaction_id: uuid.UUID | None
    external_transaction_id: str | None
    gateway: str
    event_id: str
    event_type: str
    signature_valid: bool
    processing_status: str
    retry_count: int
    error_message: str | None
    payload_json: dict[str, Any]
    received_at: datetime


class TransactionResponse(BaseModel):
    """Summary transaction response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    external_transaction_id: str
    gateway: str
    gateway_reference: str | None
    gateway_status: str
    internal_status: str
    has_status_mismatch: bool
    amount: Decimal
    currency: str
    refund_status: str
    metadata_json: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class TransactionDetailResponse(TransactionResponse):
    """Detailed transaction response including event & webhook timeline."""

    events: list[PaymentEventResponse] = Field(default_factory=list)
    webhook_deliveries: list[WebhookDeliveryResponse] = Field(
        default_factory=list
    )


class TransactionListResponse(BaseModel):
    """Paginated transaction list response."""

    items: list[TransactionResponse]
    total: int
    limit: int
    offset: int


class WebhookIngestResponse(BaseModel):
    """Result of webhook ingestion."""

    delivery_id: uuid.UUID
    event_id: str
    processing_status: str
    duplicate: bool
    transaction_id: uuid.UUID | None = None


class WebhookSimulateRequest(BaseModel):
    """Request to generate and ingest a simulated gateway webhook."""

    transaction_id: str = Field(min_length=1, max_length=128)
    gateway: str = Field(default="SIMULATED", max_length=64)
    event_id: str | None = Field(default=None, max_length=128)
    event_type: str = Field(default="payment.succeeded", max_length=64)
    gateway_status: str = Field(default="SUCCESS", max_length=32)
    gateway_reference: str | None = Field(default=None, max_length=128)
    amount: Decimal | None = Field(default=None, gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
