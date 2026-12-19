import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import UUIDPrimaryKeyMixin, utc_now


class InvestigationReport(UUIDPrimaryKeyMixin, Base):
    """Persisted output of a LangGraph payment investigation workflow."""

    __tablename__ = "investigation_reports"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    external_transaction_id: Mapped[str | None] = mapped_column(
        String(128), index=True, nullable=True
    )
    query: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    confirmed_facts_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    hypotheses_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    recommended_steps_json: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    evidence_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    sources_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    confidence_note: Mapped[str] = mapped_column(Text, nullable=False)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
