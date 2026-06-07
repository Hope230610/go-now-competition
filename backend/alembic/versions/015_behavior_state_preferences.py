"""BehaviorState extension: add preference signal fields (P3.2).

Adds preference_signals, recovery_patterns, behavioral_rhythm JSONB columns
and intervention_sensitivity float to user_behavior_state table.

Revision ID: 015_behavior_state_preferences
Revises: 014_preference_signals
Create Date: 2026-05-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "015_behavior_state_preferences"
down_revision: Union[str, None] = "014_preference_signals"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "user_behavior_state",
        sa.Column(
            "preference_signals",
            postgresql.JSONB(),
            nullable=True,
            comment="Current preference signals snapshot (from PreferenceProfile)",
        ),
    )
    op.add_column(
        "user_behavior_state",
        sa.Column(
            "recovery_patterns",
            postgresql.JSONB(),
            nullable=True,
            comment="Active recovery patterns (from preference signals)",
        ),
    )
    op.add_column(
        "user_behavior_state",
        sa.Column(
            "behavioral_rhythm",
            postgresql.JSONB(),
            nullable=True,
            comment="Behavioral rhythm signals (from preference signals)",
        ),
    )
    op.add_column(
        "user_behavior_state",
        sa.Column(
            "intervention_sensitivity",
            sa.Float(),
            nullable=False,
            server_default="0.5",
            comment="Intervention sensitivity 0.0-1.0",
        ),
    )


def downgrade() -> None:
    op.drop_column("user_behavior_state", "intervention_sensitivity")
    op.drop_column("user_behavior_state", "behavioral_rhythm")
    op.drop_column("user_behavior_state", "recovery_patterns")
    op.drop_column("user_behavior_state", "preference_signals")
