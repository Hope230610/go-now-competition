"""Preference signals: preference_signals table for user preference learning.

Creates the preference_signals table that stores extracted preference
signals (environment affinity, decision style, recovery patterns,
behavioral rhythm) per user.

Revision ID: 014_preference_signals
Revises: 013_p2_productization_modules
Create Date: 2026-05-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "014_preference_signals"
down_revision: Union[str, None] = "013_p2_productization_modules"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "preference_signals",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "signal_key",
            sa.String(50),
            nullable=False,
            comment="Signal key from closed taxonomy",
        ),
        sa.Column(
            "value",
            sa.Float(),
            nullable=False,
            comment="Signal value 0.0-1.0",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            comment="Confidence 0.0-1.0",
        ),
        sa.Column(
            "observation_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "last_updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "decay_rate",
            sa.Float(),
            nullable=False,
            comment="Half-life in days for exponential decay",
        ),
        sa.Column(
            "derived_from",
            postgresql.JSONB(),
            nullable=True,
            comment="List of behavior event IDs contributing to this signal",
        ),
        sa.Column(
            "stability_score",
            sa.Float(),
            nullable=False,
            server_default="0.0",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        comment="User preference signals extracted from behavior events",
    )
    op.create_index(
        "idx_ps_user_key",
        "preference_signals",
        ["user_id", "signal_key"],
        unique=True,
    )
    op.create_index(
        "idx_ps_user_id",
        "preference_signals",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_table("preference_signals")
