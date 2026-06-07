"""018: Governance runtime infrastructure.

Extends governance_audit_log for reward-level events,
creates governance_learning_state for adaptive pause persistence,
extends reward_signals with validation status,
extends outcome_evaluation_records with risk profile snapshot.

Revision ID: 018
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "018"
down_revision = "017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- governance_audit_log: extend for reward-level events ---
    op.add_column(
        "governance_audit_log",
        sa.Column(
            "event_type",
            sa.String(50),
            nullable=True,
            comment="Governance event type: risk_scored | reward_computed | reward_accepted | reward_rejected | reward_ignored | adaptive_learning_paused | adaptive_learning_resumed | adaptive_layer_bypassed",
        ),
    )
    op.add_column(
        "governance_audit_log",
        sa.Column(
            "event_payload",
            postgresql.JSONB(),
            nullable=True,
            comment="Full event data payload",
        ),
    )
    op.add_column(
        "governance_audit_log",
        sa.Column(
            "risk_snapshot",
            postgresql.JSONB(),
            nullable=True,
            comment="RiskProfile at time of event",
        ),
    )
    op.add_column(
        "governance_audit_log",
        sa.Column(
            "decision_trace",
            postgresql.JSONB(),
            nullable=True,
            comment="Decision pathway trace for forensic analysis",
        ),
    )
    op.create_index(
        "idx_gal_event_type",
        "governance_audit_log",
        ["event_type"],
    )

    # --- governance_learning_state: adaptive pause persistence ---
    op.create_table(
        "governance_learning_state",
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "intervention_family",
            sa.String(30),
            nullable=False,
            comment="Policy family: empathy | activation | exploration | reinforcement | density",
        ),
        sa.Column(
            "adaptive_enabled",
            sa.Boolean(),
            nullable=False,
            server_default="true",
            comment="Whether adaptive learning is active for this family",
        ),
        sa.Column(
            "pause_reason",
            sa.Text(),
            nullable=True,
            comment="Reason for pause (e.g., consecutive negative rewards)",
        ),
        sa.Column(
            "paused_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the pause was triggered",
        ),
        sa.Column(
            "consecutive_negative_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Current consecutive negative reward count",
        ),
        sa.Column(
            "last_reward_score",
            sa.Float(),
            nullable=True,
            comment="Most recent reward score for this family",
        ),
        sa.Column(
            "last_evaluated_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the last reward was evaluated",
        ),
        sa.PrimaryKeyConstraint("user_id", "intervention_family"),
        sa.Index("idx_gls_user_id", "user_id"),
        comment="Governance adaptive learning state — P3-C",
    )

    # --- reward_signals: governance validation linkage ---
    op.add_column(
        "reward_signals",
        sa.Column(
            "validation_status",
            sa.String(10),
            nullable=True,
            comment="pending | accepted | rejected | ignored",
        ),
    )
    op.add_column(
        "reward_signals",
        sa.Column(
            "governance_action",
            sa.String(10),
            nullable=True,
            comment="Governance action: ALLOW | WARN | REJECT | FREEZE",
        ),
    )

    # --- outcome_evaluation_records: risk profile snapshot ---
    op.add_column(
        "outcome_evaluation_records",
        sa.Column(
            "risk_profile_snapshot",
            postgresql.JSONB(),
            nullable=True,
            comment="RiskProfile computed during governance stage for this evaluation",
        ),
    )


def downgrade() -> None:
    op.drop_column("outcome_evaluation_records", "risk_profile_snapshot")
    op.drop_column("reward_signals", "governance_action")
    op.drop_column("reward_signals", "validation_status")
    op.drop_table("governance_learning_state")
    op.drop_index("idx_gal_event_type", table_name="governance_audit_log")
    op.drop_column("governance_audit_log", "decision_trace")
    op.drop_column("governance_audit_log", "risk_snapshot")
    op.drop_column("governance_audit_log", "event_payload")
    op.drop_column("governance_audit_log", "event_type")
