import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDPrimaryKeyMixin, utc_now


class ReconciliationRun(UUIDPrimaryKeyMixin, Base):
    """Summary of a deterministic settlement reconciliation execution."""

    __tablename__ = "reconciliation_runs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    total_settlement_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, nullable=False)
    exception_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_internal_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), nullable=False
    )
    total_settlement_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), nullable=False
    )
    row_errors_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    items = relationship(
        "ReconciliationItem",
        back_populates="run",
        cascade="all, delete-orphan",
    )


class Settlement(UUIDPrimaryKeyMixin, Base):
    """Normalized settlement row imported from a gateway report."""

    __tablename__ = "settlements"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reconciliation_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reconciliation_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_transaction_id: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    gateway: Mapped[str] = mapped_column(String(64), nullable=False)
    gateway_reference: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ReconciliationItem(UUIDPrimaryKeyMixin, Base):
    """Per-transaction deterministic reconciliation result or exception."""

    __tablename__ = "reconciliation_items"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reconciliation_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reconciliation_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"),
        nullable=True,
    )
    external_transaction_id: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    classification: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )
    internal_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    settlement_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    discrepancy_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), default=Decimal("0.0000"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32), default="OPEN", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    run = relationship("ReconciliationRun", back_populates="items")
