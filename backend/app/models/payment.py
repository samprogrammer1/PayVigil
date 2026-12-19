import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Transaction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Payment transaction tracked across internal state and payment gateway."""

    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "external_transaction_id",
            name="uq_transactions_org_ext_id",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_transaction_id: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    gateway: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    gateway_reference: Mapped[str | None] = mapped_column(
        String(128), index=True, nullable=True
    )
    gateway_status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )
    internal_status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    refund_status: Mapped[str] = mapped_column(
        String(32), default="NONE", nullable=False
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )

    events = relationship(
        "PaymentEvent",
        back_populates="transaction",
        cascade="all, delete-orphan",
        order_by="PaymentEvent.occurred_at.asc()",
    )
    webhook_deliveries = relationship(
        "WebhookDelivery",
        back_populates="transaction",
        cascade="all, delete-orphan",
        order_by="WebhookDelivery.received_at.asc()",
    )

    @property
    def has_status_mismatch(self) -> bool:
        """Return True when gateway_status and internal_status diverge."""
        return self.gateway_status.upper() != self.internal_status.upper()


class PaymentEvent(UUIDPrimaryKeyMixin, Base):
    """Idempotent payment lifecycle event for a transaction."""

    __tablename__ = "payment_events"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "event_id", name="uq_payment_events_org_event"
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    external_transaction_id: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    event_id: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    gateway: Mapped[str] = mapped_column(String(64), nullable=False)
    gateway_status: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    internal_status: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    transaction = relationship("Transaction", back_populates="events")


class WebhookDelivery(UUIDPrimaryKeyMixin, Base):
    """Audit record of an incoming payment gateway webhook delivery."""

    __tablename__ = "webhook_deliveries"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    external_transaction_id: Mapped[str | None] = mapped_column(
        String(128), index=True, nullable=True
    )
    gateway: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    event_id: Mapped[str] = mapped_column(
        String(128), index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    signature_valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )
    retry_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    transaction = relationship(
        "Transaction", back_populates="webhook_deliveries"
    )
