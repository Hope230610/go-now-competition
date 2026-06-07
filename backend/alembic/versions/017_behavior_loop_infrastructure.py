"""017: Add pending_evaluations and reward_signals tables.

PendingEvaluation: created at recommendation time, scanned by delayed worker.
RewardSignal: computed from passive behavior events, feeds adaptive scoring.

Revision ID: 017
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "017"
down_revision = "016_longitudinal_behavioral_learning"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # pending_evaluations
    op.create_table(
        "pending_evaluations",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "recommendation_item_id",
            sa.BigInteger(),
            sa.ForeignKey("recommendation_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "valence_at_recommendation",
            sa.Float(),
            nullable=False,
            comment="User's emotion valence at recommendation time [-1.0, 1.0]",
        ),
        sa.Column(
            "evaluation_window",
            sa.String(10),
            nullable=False,
            comment="Evaluation window: 24h | 7d",
        ),
        sa.Column(
            "status",
            sa.String(10),
            nullable=False,
            server_default="pending",
            comment="pending | completed | skipped",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_pe_user_status", "user_id", "status"),
        sa.Index("idx_pe_created_at", "created_at"),
        comment="Pending outcome evaluations — created at recommendation time",
    )

    # reward_signals
    op.create_table(
        "reward_signals",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "recommendation_item_id",
            sa.BigInteger(),
            sa.ForeignKey("recommendation_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reward_score",
            sa.Float(),
            nullable=False,
            comment="Computed reward score [-1.0, +1.0]",
        ),
        sa.Column(
            "component_signals",
            postgresql.JSONB(),
            nullable=False,
            comment="Breakdown of individual signal contributions",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default="0.0",
            comment="Confidence in the reward computation [0.0, 1.0]",
        ),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_rs_user_id", "user_id"),
        sa.Index("idx_rs_computed_at", "computed_at"),
        comment="Passive behavior reward signals — P3-B",
    )


def downgrade() -> None:
    op.drop_table("reward_signals")
    op.drop_table("pending_evaluations")
