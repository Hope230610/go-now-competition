"""Create reality_calibration_records table.

Revision ID: 026_reality_calibration_records
Revises: 025_outcome_evaluation_records
Create Date: 2026-05-27
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "026_reality_calibration_records"
down_revision: Union[str, None] = "025_outcome_evaluation_records"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "behavioral_calibration_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to users",
        ),
        sa.Column(
            "week_start",
            sa.Date(),
            nullable=False,
            comment="Start date of the weekly calibration window",
        ),
        sa.Column(
            "comfort_score",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Engagement-based comfort metric (0.0-1.0)",
        ),
        sa.Column(
            "activation_score",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Behavioral activation metric (0.0-1.0)",
        ),
        sa.Column(
            "divergence_detected",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="True when comfort↑ + activation↓ for 3+ consecutive weeks",
        ),
        sa.Column(
            "calibration_window",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Number of completed sessions used in calibration",
        ),
        sa.Column(
            "metadata_",
            sa.dialects.postgresql.JSONB,
            nullable=True,
            comment="Flexible calibration metadata",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("public_id", name="uq_behavioral_cal_public_id"),
        sa.UniqueConstraint(
            "user_id", "week_start", name="uq_behavioral_cal_user_week"
        ),
        comment="Weekly behavioral calibration records per user",
    )

    op.create_index(
        "idx_behavioral_cal_user",
        "behavioral_calibration_records",
        ["user_id", "week_start"],
    )


def downgrade() -> None:
    op.drop_index("idx_behavioral_cal_user", table_name="behavioral_calibration_records")
    op.drop_table("behavioral_calibration_records")