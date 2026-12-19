"""Add reconciliation_runs, settlements, and reconciliation_items tables.

Revision ID: 0006_reconciliation
Revises: 0005_audit_logs
Create Date: 2026-12-19 12:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_reconciliation"
down_revision: Union[str, Sequence[str], None] = "0005_audit_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create reconciliation tables."""
    op.create_table(
        "reconciliation_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_settlement_rows", sa.Integer(), nullable=False),
        sa.Column("matched_count", sa.Integer(), nullable=False),
        sa.Column("exception_count", sa.Integer(), nullable=False),
        sa.Column("total_internal_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("total_settlement_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("row_errors_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_reconciliation_runs_organization_id",
        "reconciliation_runs",
        ["organization_id"],
    )

    op.create_table(
        "settlements",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reconciliation_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("reconciliation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("external_transaction_id", sa.String(length=128), nullable=False),
        sa.Column("gateway", sa.String(length=64), nullable=False),
        sa.Column("gateway_reference", sa.String(length=128), nullable=True),
        sa.Column("amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_settlements_organization_id", "settlements", ["organization_id"])
    op.create_index(
        "ix_settlements_reconciliation_run_id",
        "settlements",
        ["reconciliation_run_id"],
    )

    op.create_table(
        "reconciliation_items",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reconciliation_run_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("reconciliation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "transaction_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transactions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("external_transaction_id", sa.String(length=128), nullable=False),
        sa.Column("classification", sa.String(length=32), nullable=False),
        sa.Column("internal_amount", sa.Numeric(18, 4), nullable=True),
        sa.Column("settlement_amount", sa.Numeric(18, 4), nullable=True),
        sa.Column("discrepancy_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("ai_explanation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_reconciliation_items_organization_id",
        "reconciliation_items",
        ["organization_id"],
    )
    op.create_index(
        "ix_reconciliation_items_reconciliation_run_id",
        "reconciliation_items",
        ["reconciliation_run_id"],
    )
    op.create_index(
        "ix_reconciliation_items_classification",
        "reconciliation_items",
        ["classification"],
    )


def downgrade() -> None:
    """Drop reconciliation tables."""
    op.drop_table("reconciliation_items")
    op.drop_table("settlements")
    op.drop_table("reconciliation_runs")
