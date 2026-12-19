import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class DocumentType(StrEnum):
    """Knowledge base document categories mapped to Qdrant collections."""

    PAYMENT_RUNBOOK = "payment_runbook"
    INCIDENT_KNOWLEDGE = "incident_knowledge"
    FINANCE_POLICY = "finance_policy"

    @property
    def collection_name(self) -> str:
        mapping = {
            DocumentType.PAYMENT_RUNBOOK: "payment_runbooks",
            DocumentType.INCIDENT_KNOWLEDGE: "incident_knowledge",
            DocumentType.FINANCE_POLICY: "finance_policies",
        }
        return mapping[self]


class DocumentResponse(BaseModel):
    """Indexed document metadata response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    title: str
    source: str
    document_type: str
    content_type: str
    chunk_count: int
    created_at: datetime


class ChatRequest(BaseModel):
    """Natural language RAG query request."""

    query: str = Field(min_length=2, max_length=2000)
    document_type: DocumentType | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class SourceReference(BaseModel):
    """Source citation for a RAG-generated answer."""

    document_id: str
    document_type: str
    source: str
    chunk_index: int
    score: float
    excerpt: str


class ChatResponse(BaseModel):
    """Source-grounded AI assistant response."""

    answer: str
    has_sufficient_evidence: bool
    sources: list[SourceReference] = Field(default_factory=list)
