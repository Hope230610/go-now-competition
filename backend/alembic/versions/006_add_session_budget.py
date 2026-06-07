"""Add session budget tracking fields to emotion_sessions.

Adds llm_call_count and budget_exceeded to enforce per-session
LLM call limits for economic safety.

Revision ID: 006_add_session_budget
Revises: 005_add_safety_state
Create Date: 2026-05-21
"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "006_add_session_budget"
down_revision: Union[str, None] = "005_add_safety_state"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "emotion_sessions",
        sa.Column(
            "llm_call_count",
            sa.Integer,
            nullable=False,
            server_default="0",
            comment="Number of LLM calls made in this session",
        ),
    )
    op.add_column(
        "emotion_sessions",
        sa.Column(
            "budget_exceeded",
            sa.Boolean,
            nullable=False,
            server_default="false",
            comment="True when session LLM budget was exceeded",
        ),
    )


def downgrade() -> None:
    op.drop_column("emotion_sessions", "budget_exceeded")
    op.drop_column("emotion_sessions", "llm_call_count")
