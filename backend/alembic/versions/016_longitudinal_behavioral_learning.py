"""P3.3 Longitudinal Behavioral Learning Runtime tables.

Adds recovery_cycle_profiles, longitudinal_preference_states,
temporal_behavior_profiles, outcome_evaluation_records,
reality_calibration_records, and governance_audit_log tables.

Revision ID: 016_longitudinal_behavioral_learning
Revises: 015_behavior_state_preferences
Create Date: 2026-05-24
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "016_longitudinal_behavioral_learning"
down_revision: Union[str, None] = "015_behavior_state_preferences"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. recovery_cycle_profiles
    op.create_table(
        "recovery_cycle_profiles",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recovery_velocity",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="EMA of positive emotion deltas between sessions (0.0-0.8)",
        ),
        sa.Column(
            "recovery_duration",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Average sessions between negative state and first positive state",
        ),
        sa.Column(
            "relapse_interval",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="EMA of sessions between positive and next negative state",
        ),
        sa.Column(
            "stabilization_window",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Longest consecutive session count with variance < 0.15",
        ),
        sa.Column(
            "resilience_score",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Ratio of successful recoveries to total recovery attempts (0.0-1.0)",
        ),
        sa.Column(
            "session_pair_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Total session pairs analyzed",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Profile confidence: min(0.9, session_pair_count / 10)",
        ),
        sa.Column(
            "last_updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_rcp_user_id", "user_id", unique=True),
        sa.Index("idx_rcp_confidence", "confidence"),
        comment="Longitudinal recovery cycle profiles — P3.3",
    )

    # 2. longitudinal_preference_states
    op.create_table(
        "longitudinal_preference_states",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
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
            "timescale",
            sa.String(20),
            nullable=False,
            comment="Timescale: session | short | medium | long",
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
            server_default="0.0",
            comment="Confidence 0.0-1.0 based on observation count and decay",
        ),
        sa.Column(
            "observation_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Number of observations contributing to this state",
        ),
        sa.Column(
            "last_updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "decay_rate",
            sa.Float(),
            nullable=False,
            comment="Half-life in days for exponential decay (timescale-specific)",
        ),
        sa.Column(
            "derived_from",
            postgresql.JSONB(),
            nullable=True,
            comment="List of event/session IDs that contributed to this state",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index(
            "idx_lps_user_key_timescale",
            "user_id",
            "signal_key",
            "timescale",
            unique=True,
        ),
        sa.Index("idx_lps_user_id", "user_id"),
        sa.Index("idx_lps_timescale", "timescale"),
        comment="Multi-timescale longitudinal preference states — P3.3",
    )

    # 3. temporal_behavior_profiles
    op.create_table(
        "temporal_behavior_profiles",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "time_of_day_matrix",
            postgresql.JSONB(),
            nullable=False,
            comment="24-slot vector: activity probability by hour",
        ),
        sa.Column(
            "day_of_week_matrix",
            postgresql.JSONB(),
            nullable=False,
            comment="7-slot vector: activity probability by day of week",
        ),
        sa.Column(
            "session_frequency",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Average sessions per week over last 30 days",
        ),
        sa.Column(
            "active_hours",
            postgresql.JSONB(),
            nullable=True,
            comment="Hours with >0.1 activity probability",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Profile confidence based on observation count",
        ),
        sa.Column(
            "last_updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_tbp_user_id", "user_id", unique=True),
        sa.Index("idx_tbp_confidence", "confidence"),
        comment="Temporal behavioral profiles — P3.3",
    )

    # 4. outcome_evaluation_records
    op.create_table(
        "outcome_evaluation_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "recommendation_id",
            sa.BigInteger,
            sa.ForeignKey("recommendation_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "evaluation_time",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
            comment="When this evaluation was performed",
        ),
        sa.Column(
            "emotion_delta",
            sa.Float(),
            nullable=True,
            comment="Valence change from recommendation time to evaluation time",
        ),
        sa.Column(
            "behavioral_completion",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
            comment="Did the user visit the recommended place within 48h",
        ),
        sa.Column(
            "stabilization_signal",
            sa.Float(),
            nullable=True,
            comment="Stability of emotional state at evaluation time",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Evaluation confidence based on follow-up session timing",
        ),
        sa.Column(
            "evaluation_window",
            sa.String(10),
            nullable=False,
            comment="Evaluation window: 24h | 7d",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_oer_user_id", "user_id"),
        sa.Index("idx_oer_recommendation_id", "recommendation_id"),
        sa.Index("idx_oer_evaluation_time", "evaluation_time"),
        comment="Behavioral outcome evaluation records — P3.3",
    )

    # 5. reality_calibration_records
    op.create_table(
        "reality_calibration_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "calibration_time",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
            comment="When this calibration was performed",
        ),
        sa.Column(
            "predicted_vs_actual",
            postgresql.JSONB(),
            nullable=False,
            comment="Comparison of predicted vs actual behavior",
        ),
        sa.Column(
            "calibration_score",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Overall alignment score 0.0-1.0",
        ),
        sa.Column(
            "divergence_alerts",
            postgresql.JSONB(),
            nullable=True,
            comment="List of divergence alerts detected",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_rcr_user_id", "user_id"),
        sa.Index("idx_rcr_calibration_time", "calibration_time"),
        comment="Reality calibration records — append-only audit trail — P3.3",
    )

    # 6. governance_audit_log
    op.create_table(
        "governance_audit_log",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            nullable=False,
        ),
        sa.Column(
            "signal_key",
            sa.String(50),
            nullable=False,
            comment="Signal key involved in the audited operation",
        ),
        sa.Column(
            "creation_rationale",
            sa.Text(),
            nullable=True,
            comment="Why this signal was created or modified",
        ),
        sa.Column(
            "usage_context",
            sa.Text(),
            nullable=True,
            comment="How this signal was used in scoring/intervention",
        ),
        sa.Column(
            "enforcement_point",
            sa.String(50),
            nullable=False,
            comment="Where governance was enforced: creation | scoring | deletion | validation",
        ),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_gal_user_id", "user_id"),
        sa.Index("idx_gal_enforcement_point", "enforcement_point"),
        sa.Index("idx_gal_timestamp", "timestamp"),
        comment="Governance audit log — append-only — P3.3",
    )


def downgrade() -> None:
    op.drop_table("governance_audit_log")
    op.drop_table("reality_calibration_records")
    op.drop_table("outcome_evaluation_records")
    op.drop_table("temporal_behavior_profiles")
    op.drop_table("longitudinal_preference_states")
    op.drop_table("recovery_cycle_profiles")
