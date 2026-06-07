"""P2 productization: behavior events, recommendation feedback, contextual attrs.

Creates two new tables (user_behavior_events, recommendation_feedback) and
adds a contextual_attrs JSONB column to place_emotions for P2 modules.

Revision ID: 013_p2_productization_modules
Revises: 012_fix_collection_unique_constraint
Create Date: 2026-05-23
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "013_p2_productization_modules"
down_revision: Union[str, None] = "012_fix_collection_unique_constraint"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -- user_behavior_events --
    op.create_table(
        "user_behavior_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("public_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.BigInteger(), sa.ForeignKey("emotion_sessions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(30), nullable=False),
        sa.Column("place_id", sa.BigInteger(), sa.ForeignKey("places.id", ondelete="SET NULL"), nullable=True),
        sa.Column("device_id", sa.String(100), nullable=True),
        sa.Column("event_data", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now(), nullable=True),
        comment="Atomic user behavior events — P2 behavior tracking",
    )
    op.create_index("idx_ube_user_event", "user_behavior_events", ["user_id", "event_type"])
    op.create_index("idx_ube_user_place", "user_behavior_events", ["user_id", "place_id"])
    op.create_index("idx_ube_created_at", "user_behavior_events", ["created_at"])

    # -- recommendation_feedback --
    op.create_table(
        "recommendation_feedback",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("public_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.BigInteger(), sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_item_id", sa.BigInteger(), sa.ForeignKey("recommendation_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feedback_type", sa.String(20), nullable=False),
        sa.Column("feedback_action", sa.String(30), nullable=False),
        sa.Column("feedback_value", sa.Float(), nullable=False),
        sa.Column("dwell_seconds", sa.Float(), nullable=True),
        sa.Column("metadata_", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now(), nullable=True),
        comment="Per-item recommendation feedback — P2 scoring enrichment",
    )
    op.create_index("idx_rf_user_item", "recommendation_feedback", ["user_id", "recommendation_item_id"])
    op.create_index("idx_rf_item_type", "recommendation_feedback", ["recommendation_item_id", "feedback_type"])
    op.create_index("idx_rf_created_at", "recommendation_feedback", ["created_at"])

    # -- place_emotions: add contextual_attrs --
    op.add_column(
        "place_emotions",
        sa.Column("contextual_attrs", postgresql.JSONB(), nullable=True,
                  comment="Contextual attributes: {atmosphere, crowd_level, setting, noise_level}"),
    )


def downgrade() -> None:
    # -- place_emotions: remove contextual_attrs --
    op.drop_column("place_emotions", "contextual_attrs")

    # -- recommendation_feedback --
    op.drop_index("idx_rf_created_at", table_name="recommendation_feedback")
    op.drop_index("idx_rf_item_type", table_name="recommendation_feedback")
    op.drop_index("idx_rf_user_item", table_name="recommendation_feedback")
    op.drop_table("recommendation_feedback")

    # -- user_behavior_events --
    op.drop_index("idx_ube_created_at", table_name="user_behavior_events")
    op.drop_index("idx_ube_user_place", table_name="user_behavior_events")
    op.drop_index("idx_ube_user_event", table_name="user_behavior_events")
    op.drop_table("user_behavior_events")
