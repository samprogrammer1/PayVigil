"""Add investigation_reports table for LangGraph investigations.

Revision ID: 0004_investigation_reports
Revises: 0003_documents_and_rag
Create Date: 2026-12-19 12:46:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_investigation_reports"
down_revision: Union[str, Sequence[str], None] = "0003_documents_and_rag"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create investigation_reports table."""
    op.create_table(
        "investigation_reports",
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
        sa.Column("external_transaction_id", sa.String(length=128), nullable=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("confirmed_facts_json", sa.JSON(), nullable=False),
        sa.Column("hypotheses_json", sa.JSON(), nullable=False),
        sa.Column("recommended_steps_json", sa.JSON(), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("sources_json", sa.JSON(), nullable=False),
        sa.Column("confidence_note", sa.Text(), nullable=False),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_investigation_reports_organization_id",
        "investigation_reports",
        ["organization_id"],
    )
    op.create_index(
        "ix_investigation_reports_external_transaction_id",
        "investigation_reports",
        ["external_transaction_id"],
    )
    op.create_index(
        "ix_investigation_reports_status",
        "investigation_reports",
        ["status"],
    )


def downgrade() -> None:
    """Drop investigation_reports table."""
    op.drop_table("investigation_reports")
