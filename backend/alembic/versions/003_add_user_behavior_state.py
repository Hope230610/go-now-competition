"""Phase A — Add user_behavior_state table for cross-session behavioral context.

Adds the core entity for Runtime Causality Reconstruction:
- user_behavior_state table (1:1 with users)
- Tracks behavioral state, momentum, resistance, trajectory

Revision ID: 003_add_user_behavior_state
Revises: 002_behavioral_loop
Create Date: 2026-05-20
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "003_add_user_behavior_state"
down_revision: Union[str, None] = "002_behavioral_loop"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_behavior_state",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id"),
            primary_key=True,
            comment="FK to users",
        ),
        sa.Column(
            "current_state",
            sa.String(30),
            nullable=False,
            server_default="resistant",
            comment="Behavioral state: frozen/resistant/activated/exploratory/recovering/overloaded",
        ),
        sa.Column(
            "momentum",
            sa.Float,
            nullable=False,
            server_default="0.0",
            comment="Momentum direction: -1.0 (regressing) to 1.0 (improving)",
        ),
        sa.Column(
            "resistance_level",
            sa.Float,
            nullable=False,
            server_default="0.5",
            comment="Action resistance: 0.0 (none) to 1.0 (very resistant)",
        ),
        sa.Column(
            "activation_capacity",
            sa.Float,
            nullable=False,
            server_default="0.5",
            comment="Capacity to take action: 0.0 (none) to 1.0 (full capacity)",
        ),
        sa.Column(
            "last_emotion",
            sa.String(30),
            nullable=True,
            comment="Most recent emotion label",
        ),
        sa.Column(
            "last_archetype",
            sa.String(50),
            nullable=True,
            comment="Most recent recommended archetype",
        ),
        sa.Column(
            "last_intervention",
            sa.String(50),
            nullable=True,
            comment="Most recent intervention type",
        ),
        sa.Column(
            "recent_patterns",
            postgresql.JSONB,
            nullable=True,
            server_default="[]",
            comment="Extracted behavioral patterns",
        ),
        sa.Column(
            "trajectory",
            postgresql.JSONB,
            nullable=True,
            server_default="[]",
            comment="Last 10 state snapshots",
        ),
        sa.Column(
            "success_signal",
            sa.Float,
            nullable=False,
            server_default="0.0",
            comment="Rolling success rate 0.0-1.0 from feedback outcomes",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Last update timestamp",
        ),
        comment="Cross-session behavioral state per user (Phase A: Runtime Causality)",
    )
    op.create_index("idx_ubs_user_id", "user_behavior_state", ["user_id"], unique=True)


def downgrade() -> None:
    op.drop_index("idx_ubs_user_id", table_name="user_behavior_state")
    op.drop_table("user_behavior_state")
