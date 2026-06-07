"""Add Action Intent Layer v1 audit fields to behavior_policy_logs.

Revision ID: 031_action_intent_layer
Revises: 030_emotion_space_map
Create Date: 2026-06-01
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "031_action_intent_layer"
down_revision: Union[str, None] = "030_emotion_space_map"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "behavior_policy_logs",
        sa.Column("action_intent_type", sa.String(20), nullable=True),
    )
    op.add_column(
        "behavior_policy_logs",
        sa.Column("action_intent_matched_pattern", sa.String(100), nullable=True),
    )
    op.add_column(
        "behavior_policy_logs",
        sa.Column("recommendation_required", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("behavior_policy_logs", "recommendation_required")
    op.drop_column("behavior_policy_logs", "action_intent_matched_pattern")
    op.drop_column("behavior_policy_logs", "action_intent_type")
