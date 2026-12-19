import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class InvestigationCreateRequest(BaseModel):
    """Trigger a LangGraph payment investigation."""

    query: str = Field(min_length=3, max_length=2000)
    transaction_id: str | None = Field(default=None, max_length=128)


class InvestigationReviewRequest(BaseModel):
    """Human review decision for an AI investigation report."""

    decision: Literal["APPROVED", "REJECTED"]
    review_notes: str | None = Field(default=None, max_length=2000)


class InvestigationReportResponse(BaseModel):
    """Structured investigation report returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    external_transaction_id: str | None
    query: str
    status: str
    summary: str
    confirmed_facts_json: list[str]
    hypotheses_json: list[str]
    recommended_steps_json: list[str]
    evidence_json: dict[str, Any]
    sources_json: list[dict[str, Any]]
    confidence_note: str
    review_notes: str | None
    reviewed_at: datetime | None
    created_at: datetime
