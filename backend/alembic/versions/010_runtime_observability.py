"""Add runtime observability tables for P3.1 stability layer.

Revision ID: 010_runtime_observability
Revises: 009_user_collection
Create Date: 2026-05-23
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "010_runtime_observability"
down_revision: Union[str, None] = "031_action_intent_layer"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. runtime_metrics
    op.create_table(
        "runtime_metrics",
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
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_id", sa.BigInteger, nullable=False),
        sa.Column("metric_name", sa.String(50), nullable=False),
        sa.Column("metric_value", sa.Float, nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_rm_user_metric", "user_id", "metric_name"),
        sa.Index("idx_rm_computed_at", "computed_at"),
        comment="Aggregated runtime degradation metrics — P3.1 observability",
    )

    # 2. freshness_adjustments
    op.create_table(
        "freshness_adjustments",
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
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_id", sa.BigInteger, nullable=False),
        sa.Column("session_id", sa.BigInteger, nullable=False),
        sa.Column("repetition_penalty", sa.Float, nullable=False),
        sa.Column("diversity_boost", sa.Float, nullable=False),
        sa.Column("novelty_weight", sa.Float, nullable=False),
        sa.Column("freshness_score", sa.Float, nullable=False),
        sa.Column(
            "computed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_fa_user_session", "user_id", "session_id"),
        sa.Index("idx_fa_computed_at", "computed_at"),
        comment="Per-session freshness adjustment — P3.1 anti-repetition",
    )

    # 3. prompt_drift_snapshots
    op.create_table(
        "prompt_drift_snapshots",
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
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("session_id", sa.BigInteger, nullable=False),
        sa.Column("user_id", sa.BigInteger, nullable=False),
        sa.Column("prompt_hash", sa.String(64), nullable=False),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column(
            "is_drift",
            sa.Boolean,
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Index("idx_pds_user_session", "user_id", "session_id"),
        sa.Index("idx_pds_recorded_at", "recorded_at"),
        comment="Prompt drift detection snapshots — P3.1 context budget",
    )


def downgrade() -> None:
    op.drop_table("prompt_drift_snapshots")
    op.drop_table("freshness_adjustments")
    op.drop_table("runtime_metrics")
