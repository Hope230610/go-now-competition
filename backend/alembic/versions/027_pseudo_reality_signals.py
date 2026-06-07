"""Create pseudo_reality_signals and reality_reconnection_scores tables; add behavioral_level to action_outcome_records.

Revision ID: 027_pseudo_reality_signals
Revises: 026_reality_calibration_records
Create Date: 2026-05-27
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "027_pseudo_reality_signals"
down_revision: Union[str, None] = "026_reality_calibration_records"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- pseudo_reality_signals ---
    op.create_table(
        "pseudo_reality_signals",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "action_session_id",
            sa.BigInteger,
            sa.ForeignKey("action_sessions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to originating action session",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to users",
        ),
        sa.Column("activation_signals", JSONB, nullable=True, comment="Action initiation signals"),
        sa.Column("abandonment_signals", JSONB, nullable=True, comment="Behavioral interruption signals"),
        sa.Column("reality_contact_signals", JSONB, nullable=True, comment="Reality contact proxy signals"),
        sa.Column("hesitation_signals", JSONB, nullable=True, comment="Hesitation structure signals"),
        sa.Column("reflection_signals", JSONB, nullable=True, comment="Reflection quality signals"),
        sa.Column("trajectory_signals", JSONB, nullable=True, comment="Behavioral trajectory signals"),
        sa.Column("activation_score", sa.Float(), nullable=True, comment="Aggregated activation score (0.0-1.0)"),
        sa.Column("abandonment_penalty", sa.Float(), nullable=True, comment="Aggregated abandonment penalty (0.0-1.0)"),
        sa.Column("reality_contact_score", sa.Float(), nullable=True, comment="Aggregated reality contact proxy (0.0-1.0)"),
        sa.Column("hesitation_score", sa.Float(), nullable=True, comment="Aggregated hesitation structure score (0.0-1.0)"),
        sa.Column("reflection_stability", sa.Float(), nullable=True, comment="Aggregated reflection stability (0.0-1.0)"),
        sa.Column("trajectory_improvement", sa.Float(), nullable=True, comment="Aggregated trajectory improvement (0.0-1.0)"),
        sa.Column("signal_confidence", sa.Float(), nullable=False, server_default="0.0", comment="Overall signal confidence (0.0-1.0)"),
        sa.Column("is_degraded", sa.Boolean(), nullable=False, server_default="false", comment="True if computation failed"),
        sa.Column("collection_trigger", sa.String(30), nullable=True, comment="Trigger: creation, transition, closure"),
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
        sa.UniqueConstraint("public_id", name="uq_pseudo_reality_signals_public_id"),
        comment="Pseudo-reality signal vectors for behavioral recovery inference",
    )

    op.create_index(
        "idx_pseudo_reality_signals_session",
        "pseudo_reality_signals",
        ["action_session_id"],
    )
    op.create_index(
        "idx_pseudo_reality_signals_user",
        "pseudo_reality_signals",
        ["user_id", "created_at"],
    )

    # --- reality_reconnection_scores ---
    op.create_table(
        "reality_reconnection_scores",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "action_session_id",
            sa.BigInteger,
            sa.ForeignKey("action_sessions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to originating action session",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to users",
        ),
        sa.Column("rrs", sa.Float(), nullable=False, server_default="0.0", comment="Reality Reconnection Score (0.0-1.0)"),
        sa.Column("rrs_confidence", sa.Float(), nullable=False, server_default="0.0", comment="RRS confidence (0.0-1.0)"),
        sa.Column("component_scores", JSONB, nullable=True, comment="Component scores for audit"),
        sa.Column("signal_count", sa.SmallInteger(), nullable=False, server_default="0", comment="Number of contributing signal categories"),
        sa.Column("weights_used", JSONB, nullable=True, comment="Weight distribution used"),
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
        sa.UniqueConstraint("public_id", name="uq_rrs_public_id"),
        comment="Per-session Reality Reconnection Scores",
    )

    op.create_index(
        "idx_rrs_session",
        "reality_reconnection_scores",
        ["action_session_id"],
    )
    op.create_index(
        "idx_rrs_user",
        "reality_reconnection_scores",
        ["user_id", "created_at"],
    )

    # --- Add behavioral_level to action_outcome_records ---
    op.add_column(
        "action_outcome_records",
        sa.Column(
            "behavioral_level",
            sa.SmallInteger(),
            nullable=True,
            comment="Behavioral recovery level 0-5 (NULL for legacy rows)",
        ),
    )


def downgrade() -> None:
    op.drop_column("action_outcome_records", "behavioral_level")

    op.drop_index("idx_rrs_user", table_name="reality_reconnection_scores")
    op.drop_index("idx_rrs_session", table_name="reality_reconnection_scores")
    op.drop_table("reality_reconnection_scores")

    op.drop_index("idx_pseudo_reality_signals_user", table_name="pseudo_reality_signals")
    op.drop_index("idx_pseudo_reality_signals_session", table_name="pseudo_reality_signals")
    op.drop_table("pseudo_reality_signals")
