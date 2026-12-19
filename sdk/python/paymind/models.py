from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class Transaction(BaseModel):
    """Tracked payment transaction returned by PayMind API."""

    id: str
    organization_id: str
    external_transaction_id: str
    gateway: str
    gateway_reference: str | None = None
    gateway_status: str
    internal_status: str
    has_status_mismatch: bool
    amount: Decimal
    currency: str
    refund_status: str
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class PaymentEvent(BaseModel):
    """Payment lifecycle event returned by PayMind API."""

    id: str
    organization_id: str
    transaction_id: str | None = None
    external_transaction_id: str
    event_id: str
    event_type: str
    gateway: str
    gateway_status: str | None = None
    internal_status: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime
    created_at: datetime


class WebhookIngestResult(BaseModel):
    """Webhook ingestion result returned by PayMind API."""

    delivery_id: str
    event_id: str
    processing_status: str
    duplicate: bool
    transaction_id: str | None = None
