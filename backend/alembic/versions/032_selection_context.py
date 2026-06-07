"""Add selection_context to recommendation_feedback

Revision ID: 032
Revises: 031_action_intent_layer
Create Date: 2026-06-03
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "032"
down_revision = "031_action_intent_layer"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "recommendation_feedback",
        sa.Column(
            "selection_context",
            postgresql.JSONB(),
            nullable=True,
            comment="Top-K selection context: selected_rank, total_options, unselected_item_ids",
        ),
    )


def downgrade() -> None:
    op.drop_column("recommendation_feedback", "selection_context")
