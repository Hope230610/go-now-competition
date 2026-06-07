"""Add noise_level column to ugc_features

Revision ID: 035
Revises: 034
Create Date: 2026-06-06
"""

from alembic import op
import sqlalchemy as sa

revision = "035"
down_revision = "034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ugc_features",
        sa.Column("noise_level", sa.Float(), nullable=False, server_default="0.5"),
    )


def downgrade() -> None:
    op.drop_column("ugc_features", "noise_level")
