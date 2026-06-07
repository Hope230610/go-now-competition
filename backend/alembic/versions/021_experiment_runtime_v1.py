"""Add behavioral experiment runtime v1 tables.

Revision ID: 021_experiment_runtime_v1
Revises: 020_preference_shadow_fields
Create Date: 2026-05-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "021_experiment_runtime_v1"
down_revision: Union[str, None] = "020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create experiment_definitions table
    op.create_table(
        "experiment_definitions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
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
            nullable=True,
            onupdate=sa.func.now(),
        ),
        sa.Column(
            "experiment_id",
            sa.String(100),
            nullable=False,
            comment="Unique experiment identifier (e.g. exp_empathy_001)",
        ),
        sa.Column(
            "name",
            sa.String(200),
            nullable=False,
            comment="Human-readable experiment name",
        ),
        sa.Column(
            "hypothesis",
            sa.Text,
            nullable=False,
            comment="What this experiment aims to validate",
        ),
        sa.Column(
            "dimension",
            sa.String(50),
            nullable=False,
            comment="Intervention dimension (e.g. EMPATHY_INTENSITY, INFO_DENSITY)",
        ),
        sa.Column(
            "start_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Experiment planned start date",
        ),
        sa.Column(
            "end_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Experiment planned end date",
        ),
        sa.Column(
            "min_sample_size",
            sa.Integer,
            nullable=False,
            server_default="30",
            comment="Minimum users per variant for statistical validity",
        ),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="draft",
            comment="Lifecycle status: draft/active/paused/completed/archived",
        ),
        sa.Column(
            "created_by",
            sa.String(100),
            nullable=True,
            comment="Operator who created the experiment",
        ),
        sa.UniqueConstraint("public_id", name="uq_experiment_definitions_public_id"),
        sa.UniqueConstraint("experiment_id", name="uq_experiment_definitions_experiment_id"),
        sa.Index("idx_experiment_definitions_active", "status"),
        sa.Index("idx_experiment_definitions_dimension", "dimension"),
        comment="Behavioral experiment definitions — v1 single-dimension experiments",
    )

    # 2. Create dimension_variants table
    op.create_table(
        "dimension_variants",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "experiment_definition_id",
            sa.BigInteger,
            sa.ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to experiment definition",
        ),
        sa.Column(
            "variant_name",
            sa.String(100),
            nullable=False,
            comment="Variant identifier (e.g. 'high_empathy', 'control')",
        ),
        sa.Column(
            "variant_value",
            sa.String(100),
            nullable=False,
            comment="Dimension-specific value (e.g. 'high', 'low', 'control')",
        ),
        sa.Column(
            "parameter_overrides",
            postgresql.JSONB,
            nullable=False,
            comment="Intervention dial parameter overrides",
        ),
        sa.Column(
            "is_control",
            sa.Boolean,
            nullable=False,
            server_default="false",
            comment="Whether this is the control variant",
        ),
        sa.Column(
            "description",
            sa.String(500),
            nullable=True,
            comment="Human-readable description of what this variant tests",
        ),
        sa.UniqueConstraint("public_id", name="uq_dimension_variants_public_id"),
        sa.Index("idx_dimension_variants_experiment", "experiment_definition_id"),
        comment="Dimension variant definitions for behavioral experiments",
    )

    # 3. Create variant_assignments table
    op.create_table(
        "variant_assignments",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="User ID",
        ),
        sa.Column(
            "experiment_definition_id",
            sa.BigInteger,
            sa.ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to experiment definition",
        ),
        sa.Column(
            "variant_name",
            sa.String(100),
            nullable=False,
            comment="Assigned variant name",
        ),
        sa.Column(
            "hash_bucket",
            sa.Integer,
            nullable=False,
            comment="Hash bucket (0-99) used for assignment",
        ),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
            comment="Timestamp of assignment",
        ),
        sa.UniqueConstraint("public_id", name="uq_variant_assignments_public_id"),
        sa.UniqueConstraint(
            "user_id",
            "experiment_definition_id",
            name="uq_variant_assignments_user_experiment",
        ),
        sa.Index("idx_variant_assignments_user", "user_id"),
        sa.Index("idx_variant_assignments_experiment", "experiment_definition_id"),
        comment="Deterministic user-to-variant assignments for behavioral experiments",
    )

    # 4. Create exposure_records table
    op.create_table(
        "exposure_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to the emotion session",
        ),
        sa.Column(
            "experiment_definition_id",
            sa.BigInteger,
            sa.ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to experiment definition",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="User ID for querying",
        ),
        sa.Column(
            "variant_name",
            sa.String(100),
            nullable=False,
            comment="Assigned variant name",
        ),
        sa.Column(
            "applied_parameters",
            postgresql.JSONB,
            nullable=False,
            comment="Final InterventionProfile parameters after all overrides",
        ),
        sa.Column(
            "behavioral_state_snapshot",
            postgresql.JSONB,
            nullable=False,
            comment="Frozen behavioral state at exposure time",
        ),
        sa.Column(
            "policy_applied",
            sa.String(50),
            nullable=False,
            comment="Policy name that was applied",
        ),
        sa.Column(
            "pipeline_outcome",
            sa.String(20),
            nullable=False,
            server_default="success",
            comment="Pipeline outcome: success/failed",
        ),
        sa.UniqueConstraint("public_id", name="uq_exposure_records_public_id"),
        sa.Index("idx_exposure_records_session", "session_id"),
        sa.Index("idx_exposure_records_experiment", "experiment_definition_id"),
        sa.Index("idx_exposure_records_user", "user_id"),
        comment="Exposure records — what intervention was actually delivered per session",
    )

    # 5. Create attribution_records table
    op.create_table(
        "attribution_records",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "exposure_record_id",
            sa.BigInteger,
            sa.ForeignKey("exposure_records.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to the exposure record",
        ),
        sa.Column(
            "outcome_evaluation_record_id",
            sa.BigInteger,
            sa.ForeignKey("outcome_evaluation_records.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to the outcome evaluation record",
        ),
        sa.Column(
            "experiment_definition_id",
            sa.BigInteger,
            sa.ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to experiment definition",
        ),
        sa.Column(
            "variant_name",
            sa.String(100),
            nullable=False,
            comment="Variant name at time of exposure",
        ),
        sa.Column(
            "dimension",
            sa.String(50),
            nullable=False,
            comment="Intervention dimension",
        ),
        sa.Column(
            "evaluation_window",
            sa.String(10),
            nullable=False,
            comment="Evaluation window: 24h or 7d",
        ),
        sa.Column(
            "attribution_confidence",
            sa.Float,
            nullable=False,
            comment="Confidence score (0-1) based on data quality",
        ),
        sa.Column(
            "is_low_confidence",
            sa.Boolean,
            nullable=False,
            server_default="false",
            comment="True if attribution_confidence < 0.3",
        ),
        sa.UniqueConstraint("public_id", name="uq_attribution_records_public_id"),
        sa.Index("idx_attribution_records_experiment", "experiment_definition_id"),
        sa.Index("idx_attribution_records_exposure", "exposure_record_id"),
        sa.Index("idx_attribution_records_outcome", "outcome_evaluation_record_id"),
        sa.Index("idx_attribution_records_variant", "variant_name"),
        comment="Attribution records — behavioral experiment outcome attribution",
    )

    # 6. Create learning_insights table
    op.create_table(
        "learning_insights",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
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
            nullable=True,
            onupdate=sa.func.now(),
        ),
        sa.Column(
            "experiment_definition_id",
            sa.BigInteger,
            sa.ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to experiment definition",
        ),
        sa.Column(
            "insight_type",
            sa.String(30),
            nullable=False,
            comment="Insight type: variant_winner/state_interaction/no_signal/insufficient_data",
        ),
        sa.Column(
            "dimension",
            sa.String(50),
            nullable=False,
            comment="Intervention dimension",
        ),
        sa.Column(
            "findings",
            postgresql.JSONB,
            nullable=False,
            comment="Structured findings: effect_size, confidence_interval, state_segments",
        ),
        sa.Column(
            "confidence_level",
            sa.String(10),
            nullable=False,
            comment="Overall confidence: high/medium/low",
        ),
        sa.Column(
            "sample_sizes",
            postgresql.JSONB,
            nullable=False,
            comment="Per-variant, per-state N counts",
        ),
        sa.Column(
            "report_markdown",
            sa.Text,
            nullable=True,
            comment="Full human-readable learning report in markdown",
        ),
        sa.Column(
            "review_status",
            sa.String(20),
            nullable=False,
            server_default="pending_review",
            comment="Governance review status: pending_review/approved/rejected/archived",
        ),
        sa.Column(
            "review_reason",
            sa.Text,
            nullable=True,
            comment="Reason for approval/rejection by governance reviewer",
        ),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp of governance review",
        ),
        sa.UniqueConstraint("public_id", name="uq_learning_insights_public_id"),
        sa.Index("idx_learning_insights_experiment", "experiment_definition_id"),
        sa.Index("idx_learning_insights_review_status", "review_status"),
        comment="Behavioral learning insights — governance-reviewed experiment findings",
    )


def downgrade() -> None:
    op.drop_table("learning_insights")
    op.drop_table("attribution_records")
    op.drop_table("exposure_records")
    op.drop_table("variant_assignments")
    op.drop_table("dimension_variants")
    op.drop_table("experiment_definitions")
