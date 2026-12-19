"""Add transactions, payment_events, and webhook_deliveries tables.

Revision ID: 0002_payment_core
Revises: 0001_auth_and_multitenancy
Create Date: 2026-12-19 12:36:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_payment_core"
down_revision: Union[str, Sequence[str], None] = "0001_auth_and_multitenancy"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create transactions, payment_events, and webhook_deliveries tables."""
    op.create_table(
        "transactions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("external_transaction_id", sa.String(length=128), nullable=False),
        sa.Column("gateway", sa.String(length=64), nullable=False),
        sa.Column("gateway_reference", sa.String(length=128), nullable=True),
        sa.Column("gateway_status", sa.String(length=32), nullable=False),
        sa.Column("internal_status", sa.String(length=32), nullable=False),
        sa.Column("amount", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column(
            "refund_status",
            sa.String(length=32),
            nullable=False,
            server_default="NONE",
        ),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "organization_id",
            "external_transaction_id",
            name="uq_transactions_org_ext_id",
        ),
    )
    op.create_index("ix_transactions_organization_id", "transactions", ["organization_id"])
    op.create_index(
        "ix_transactions_external_transaction_id",
        "transactions",
        ["external_transaction_id"],
    )
    op.create_index("ix_transactions_gateway", "transactions", ["gateway"])
    op.create_index("ix_transactions_gateway_reference", "transactions", ["gateway_reference"])
    op.create_index("ix_transactions_gateway_status", "transactions", ["gateway_status"])
    op.create_index("ix_transactions_internal_status", "transactions", ["internal_status"])

    op.create_table(
        "payment_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "transaction_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transactions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("external_transaction_id", sa.String(length=128), nullable=False),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("gateway", sa.String(length=64), nullable=False),
        sa.Column("gateway_status", sa.String(length=32), nullable=True),
        sa.Column("internal_status", sa.String(length=32), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "organization_id", "event_id", name="uq_payment_events_org_event"
        ),
    )
    op.create_index("ix_payment_events_organization_id", "payment_events", ["organization_id"])
    op.create_index("ix_payment_events_transaction_id", "payment_events", ["transaction_id"])
    op.create_index(
        "ix_payment_events_external_transaction_id",
        "payment_events",
        ["external_transaction_id"],
    )
    op.create_index("ix_payment_events_event_id", "payment_events", ["event_id"])

    op.create_table(
        "webhook_deliveries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "transaction_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transactions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("external_transaction_id", sa.String(length=128), nullable=True),
        sa.Column("gateway", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("signature_valid", sa.Boolean(), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_webhook_deliveries_organization_id",
        "webhook_deliveries",
        ["organization_id"],
    )
    op.create_index(
        "ix_webhook_deliveries_transaction_id",
        "webhook_deliveries",
        ["transaction_id"],
    )
    op.create_index(
        "ix_webhook_deliveries_external_transaction_id",
        "webhook_deliveries",
        ["external_transaction_id"],
    )
    op.create_index("ix_webhook_deliveries_gateway", "webhook_deliveries", ["gateway"])
    op.create_index("ix_webhook_deliveries_event_id", "webhook_deliveries", ["event_id"])
    op.create_index(
        "ix_webhook_deliveries_processing_status",
        "webhook_deliveries",
        ["processing_status"],
    )


def downgrade() -> None:
    """Drop payment core tables."""
    op.drop_table("webhook_deliveries")
    op.drop_table("payment_events")
    op.drop_table("transactions")
