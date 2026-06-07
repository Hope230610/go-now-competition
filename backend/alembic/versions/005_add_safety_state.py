"""Add safety_states table for cross-session crisis protection.

Tracks crisis events per device to enforce elevated protection
on subsequent sessions.

Revision ID: 005_add_safety_state
Revises: 004_identity_runtime
Create Date: 2026-05-21
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "005_add_safety_state"
down_revision: Union[str, None] = "004_identity_runtime"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "safety_states",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "device_id",
            sa.String(100),
            nullable=False,
            unique=True,
            comment="Device identifier (X-Device-ID header)",
        ),
        sa.Column(
            "safety_level",
            sa.String(20),
            nullable=False,
            server_default="none",
            comment="Protection level: none | elevated | locked",
        ),
        sa.Column(
            "crisis_count",
            sa.Integer,
            nullable=False,
            server_default="0",
            comment="Total crisis events recorded for this device",
        ),
        sa.Column(
            "crisis_count_24h",
            sa.Integer,
            nullable=False,
            server_default="0",
            comment="Crisis events in last 24 hours",
        ),
        sa.Column(
            "last_crisis_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp of most recent crisis event",
        ),
        sa.Column(
            "elevated_until",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When elevated protection expires",
        ),
        sa.Column(
            "locked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When LOCKED state was entered",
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
            onupdate=sa.func.now(),
            nullable=True,
        ),
        sa.Index("ix_safety_states_device_id", "device_id"),
        sa.Index("ix_safety_states_safety_level", "safety_level"),
        comment="Cross-session crisis protection state per device",
    )


def downgrade() -> None:
    op.drop_table("safety_states")
