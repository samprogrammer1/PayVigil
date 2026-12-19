"""Add usage_records table for tenant usage metering.

Revision ID: 0007_usage_and_saas
Revises: 0006_reconciliation
Create Date: 2026-12-19 13:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007_usage_and_saas"
down_revision: Union[str, Sequence[str], None] = "0006_reconciliation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create usage_records table."""
    op.create_table(
        "usage_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_usage_records_organization_id",
        "usage_records",
        ["organization_id"],
    )
    op.create_index(
        "ix_usage_records_event_type",
        "usage_records",
        ["event_type"],
    )


def downgrade() -> None:
    """Drop usage_records table."""
    op.drop_table("usage_records")
