"""Add integration_configs table.

Revision ID: 0008_integration_configs
Revises: 0007_usage_and_saas
Create Date: 2026-12-19 13:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008_integration_configs"
down_revision: Union[str, Sequence[str], None] = "0007_usage_and_saas"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create integration_configs table."""
    op.create_table(
        "integration_configs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("connector_type", sa.String(length=64), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("secret_hash_or_ref", sa.String(length=512), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("health_status", sa.String(length=32), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_integration_configs_organization_id",
        "integration_configs",
        ["organization_id"],
    )
    op.create_index(
        "ix_integration_configs_connector_type",
        "integration_configs",
        ["connector_type"],
    )


def downgrade() -> None:
    """Drop integration_configs table."""
    op.drop_table("integration_configs")
