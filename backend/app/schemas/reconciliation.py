import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ReconciliationItemResponse(BaseModel):
    """Per-transaction reconciliation result."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    reconciliation_run_id: uuid.UUID
    transaction_id: uuid.UUID | None
    external_transaction_id: str
    classification: str
    internal_amount: Decimal | None
    settlement_amount: Decimal | None
    discrepancy_amount: Decimal
    currency: str
    review_status: str
    notes: str | None
    ai_explanation: str | None
    created_at: datetime


class ReconciliationRunResponse(BaseModel):
    """Summary of a reconciliation run."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    source_filename: str
    status: str
    total_settlement_rows: int
    matched_count: int
    exception_count: int
    total_internal_amount: Decimal
    total_settlement_amount: Decimal
    row_errors_json: list[dict[str, Any]]
    created_at: datetime


class ReconciliationRunDetailResponse(ReconciliationRunResponse):
    """Detailed reconciliation run including all items."""

    items: list[ReconciliationItemResponse] = Field(default_factory=list)


class ReconciliationExceptionReviewRequest(BaseModel):
    """Finance review decision for a reconciliation exception."""

    review_status: Literal["RESOLVED", "IGNORED"]
    notes: str | None = Field(default=None, max_length=2000)
