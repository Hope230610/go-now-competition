"""Add reconnect metadata columns to action_sessions table.

Revision ID: 024_action_session_reconnect
Revises: 023_action_sessions
Create Date: 2026-05-27
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "024_action_session_reconnect"
down_revision: Union[str, None] = "023_action_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "action_sessions",
        sa.Column(
            "reconnect_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
            comment="Whether this session needs re-entry prompting",
        ),
    )
    op.add_column(
        "action_sessions",
        sa.Column(
            "last_active_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Last time user interacted with this action session",
        ),
    )
    op.add_column(
        "action_sessions",
        sa.Column(
            "pending_intervention",
            sa.String(50),
            nullable=True,
            comment="Pending intervention type set by scheduler",
        ),
    )
    op.add_column(
        "action_sessions",
        sa.Column(
            "resume_priority",
            sa.Float(),
            nullable=True,
            comment="Re-entry priority score (0.0-1.0)",
        ),
    )
    op.create_index(
        "idx_action_sessions_reconnect",
        "action_sessions",
        ["user_id", "reconnect_required", "resume_priority"],
    )


def downgrade() -> None:
    op.drop_index("idx_action_sessions_reconnect", table_name="action_sessions")
    op.drop_column("action_sessions", "resume_priority")
    op.drop_column("action_sessions", "pending_intervention")
    op.drop_column("action_sessions", "last_active_at")
    op.drop_column("action_sessions", "reconnect_required")