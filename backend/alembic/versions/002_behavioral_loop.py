"""P2 — Behavioral loop schema extensions.

Adds behavioral loop support:
- Extends session_status enum: +active, +feedback_pending, +closed
- Extends feedback_status enum: +completed (expired already exists)
- Adds outcome columns to recommendations: outcome_score, went_outcome,
  satisfaction, feedback_at, mood_after

Revision ID: 002_behavioral_loop
Revises: 001_initial
Create Date: 2026-05-20
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "002_behavioral_loop"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extend session_status enum with new values
    op.execute("ALTER TYPE session_status ADD VALUE IF NOT EXISTS 'active'")
    op.execute("ALTER TYPE session_status ADD VALUE IF NOT EXISTS 'feedback_pending'")
    op.execute("ALTER TYPE session_status ADD VALUE IF NOT EXISTS 'closed'")

    # 2. Extend feedback_status enum with new value
    #    (expired already exists in the enum from 001_initial)
    op.execute("ALTER TYPE feedback_status ADD VALUE IF NOT EXISTS 'completed'")

    # 3. Add outcome columns to recommendations
    op.add_column(
        "recommendations",
        sa.Column("outcome_score", sa.Float, nullable=True,
                  comment="Computed outcome score 0.0-1.0 from feedback"),
    )
    op.add_column(
        "recommendations",
        sa.Column("went_outcome", sa.Boolean, nullable=True,
                  comment="True=user went out, False=didn't, None=unknown"),
    )
    op.add_column(
        "recommendations",
        sa.Column("satisfaction", sa.Integer, nullable=True,
                  comment="User-reported satisfaction 1-5"),
    )
    op.add_column(
        "recommendations",
        sa.Column("feedback_at", sa.DateTime(timezone=True), nullable=True,
                  comment="Timestamp when feedback was submitted"),
    )
    op.add_column(
        "recommendations",
        sa.Column("mood_after", sa.String(20), nullable=True,
                  comment="Post-action mood: worse/same/better/much_better"),
    )


def downgrade() -> None:
    # Drop added columns
    op.drop_column("recommendations", "mood_after")
    op.drop_column("recommendations", "feedback_at")
    op.drop_column("recommendations", "satisfaction")
    op.drop_column("recommendations", "went_outcome")
    op.drop_column("recommendations", "outcome_score")

    # Note: PostgreSQL does not support removing individual ENUM values.
    # The enum values 'active', 'feedback_pending', 'closed', 'completed'
    # remain in the enum type but are unused after downgrade.
