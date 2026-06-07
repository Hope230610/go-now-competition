"""Add Behavior Control Layer v1 — policy logs + behavior state extensions.

Revision ID: 011_add_behavior_control_layer
Revises: 010_add_experiment_tables
Create Date: 2026-05-22
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "011_add_behavior_control_layer"
down_revision: Union[str, None] = "010_add_experiment_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create behavior_policy_logs table
    op.create_table(
        "behavior_policy_logs",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            nullable=False,
            comment="FK to emotion_sessions",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            nullable=False,
            comment="FK to users",
        ),
        # Behavior probability snapshot
        sa.Column("p_go_out", sa.Float, nullable=True),
        sa.Column("p_stay_home", sa.Float, nullable=True),
        sa.Column("p_delay_action", sa.Float, nullable=True),
        sa.Column("probability_confidence", sa.Float, nullable=True),
        sa.Column("signal_quality", sa.String(20), nullable=True),
        # Policy decision
        sa.Column(
            "policy",
            sa.String(30),
            nullable=False,
            comment="Intervention policy: empathy_only/gentle_push/memory_reinforce/...",
        ),
        sa.Column(
            "policy_source",
            sa.String(20),
            nullable=False,
            server_default="rule",
            comment="Decision source: rule/experiment/override",
        ),
        sa.Column(
            "strength",
            sa.Float,
            nullable=False,
            server_default="0.5",
            comment="Intervention strength 0.0-1.0",
        ),
        # Behavior state snapshot
        sa.Column("behavior_state", sa.String(30), nullable=True),
        sa.Column("momentum", sa.Float, nullable=True),
        sa.Column("resistance_level", sa.Float, nullable=True),
        sa.Column("activation_capacity", sa.Float, nullable=True),
        sa.Column("success_signal", sa.Float, nullable=True),
        sa.Column("fatigue_level", sa.Float, nullable=True),
        # Emotion snapshot
        sa.Column("emotion_primary", sa.String(30), nullable=True),
        sa.Column("emotion_intensity", sa.Float, nullable=True),
        sa.Column("emotion_valence", sa.Float, nullable=True),
        # Experiment context
        sa.Column("experiment_id", sa.String(100), nullable=True),
        sa.Column("experiment_variant", sa.String(50), nullable=True),
        # Execution info
        sa.Column(
            "pipeline_path",
            sa.String(20),
            nullable=True,
            comment="Pipeline path taken: full/silent",
        ),
        sa.Column(
            "steps_skipped",
            postgresql.ARRAY(sa.Text),
            nullable=True,
        ),
        # Outcome (backfilled on feedback)
        sa.Column("went_outcome", sa.Boolean, nullable=True),
        sa.Column("satisfaction", sa.Integer, nullable=True),
        sa.Column("mood_after", sa.String(20), nullable=True),
        sa.Index("idx_bpl_user_id", "user_id"),
        sa.Index("idx_bpl_session_id", "session_id"),
        sa.Index("idx_bpl_policy", "policy"),
        sa.Index("idx_bpl_experiment", "experiment_id", "experiment_variant"),
        comment="Per-session intervention policy decision audit log (Behavior Control Layer v1)",
    )

    # 2. Add new columns to user_behavior_state
    op.add_column(
        "user_behavior_state",
        sa.Column(
            "fatigue_level",
            sa.Float,
            nullable=False,
            server_default="0.0",
            comment="Fatigue level 0.0-1.0",
        ),
    )
    op.add_column(
        "user_behavior_state",
        sa.Column(
            "last_policy",
            sa.String(30),
            nullable=True,
            comment="Most recent intervention policy name",
        ),
    )
    op.add_column(
        "user_behavior_state",
        sa.Column(
            "last_policy_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp of last policy decision",
        ),
    )


def downgrade() -> None:
    op.drop_column("user_behavior_state", "last_policy_at")
    op.drop_column("user_behavior_state", "last_policy")
    op.drop_column("user_behavior_state", "fatigue_level")
    op.drop_table("behavior_policy_logs")
