"""Add experiment tables for A/B testing infrastructure.

Revision ID: 010_add_experiment_tables
Revises: 009_user_collection
Create Date: 2026-05-22
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "010_add_experiment_tables"
down_revision: Union[str, None] = "009_user_collection"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create experiment_configs table
    op.create_table(
        "experiment_configs",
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
            "experiment_id",
            sa.String(100),
            nullable=False,
            comment="Unique experiment identifier (e.g. exp_tone_shift_001)",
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
            "start_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Experiment start date",
        ),
        sa.Column(
            "end_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Experiment end date",
        ),
        sa.Column(
            "variants",
            postgresql.JSONB,
            nullable=False,
            comment="Variant definitions: [{name, description}]",
        ),
        sa.Column(
            "min_sample_size",
            sa.Integer,
            nullable=False,
            server_default="20",
            comment="Minimum users per variant for statistical validity",
        ),
        sa.Column(
            "is_active",
            sa.Boolean,
            nullable=False,
            server_default="false",
            comment="Whether this experiment is currently running",
        ),
        sa.UniqueConstraint("public_id", name="uq_experiment_configs_public_id"),
        sa.UniqueConstraint("experiment_id", name="uq_experiment_configs_experiment_id"),
        sa.Index("idx_experiment_configs_active", "is_active"),
        comment="A/B experiment configuration and variant definitions",
    )

    # 2. Create user_assignments table
    op.create_table(
        "user_assignments",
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
            comment="Assigned user ID",
        ),
        sa.Column(
            "experiment_config_id",
            sa.BigInteger,
            sa.ForeignKey("experiment_configs.id", ondelete="CASCADE"),
            nullable=False,
            comment="Reference to experiment configuration",
        ),
        sa.Column(
            "variant",
            sa.String(50),
            nullable=False,
            comment="Assigned variant name (e.g. Control, ToneShift)",
        ),
        sa.Column(
            "hash_bucket",
            sa.Integer,
            nullable=False,
            comment="Hash bucket used for assignment (0-99)",
        ),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
            comment="When the assignment was created",
        ),
        sa.UniqueConstraint("public_id", name="uq_user_assignments_public_id"),
        sa.UniqueConstraint(
            "user_id",
            "experiment_config_id",
            name="uq_user_assignments_user_experiment",
        ),
        sa.Index("idx_user_assignments_user", "user_id"),
        sa.Index("idx_user_assignments_experiment", "experiment_config_id"),
        comment="Deterministic user-to-variant assignment for A/B experiments",
    )

    # 3. Add experiment_context column to emotion_sessions
    op.add_column(
        "emotion_sessions",
        sa.Column(
            "experiment_context",
            postgresql.JSONB,
            nullable=True,
            comment="Experiment context: {experiment_id, variant, memory_injected, memory_surface}",
        ),
    )


def downgrade() -> None:
    op.drop_column("emotion_sessions", "experiment_context")
    op.drop_table("user_assignments")
    op.drop_table("experiment_configs")
