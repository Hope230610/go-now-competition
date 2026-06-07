"""Create action_sessions table for MBAL action lifecycle.

Revision ID: 023_action_sessions
Revises: 022_attribution_linkage
Create Date: 2026-05-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "023_action_sessions"
down_revision: Union[str, None] = "022_attribution_linkage"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create action_state enum type (idempotent)
    op.execute(
        "DO $$ BEGIN "
        "CREATE TYPE action_state_enum AS ENUM "
        "('NAVIGATING', 'DEPARTED', 'ARRIVED', 'ABANDONED', 'REFLECTED'); "
        "EXCEPTION WHEN duplicate_object THEN NULL; END $$;"
    )

    # Create table only if not already present
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "action_sessions" in inspector.get_table_names():
        return

    op.create_table(
        "action_sessions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            unique=True,
            comment="Public-facing UUID for API references",
        ),
        sa.Column(
            "emotion_session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to originating emotion session",
        ),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            comment="FK to users",
        ),
        sa.Column(
            "place_id",
            sa.BigInteger,
            sa.ForeignKey("places.id", ondelete="SET NULL"),
            nullable=True,
            comment="FK to destination place",
        ),
        sa.Column(
            "place_name",
            sa.String(200),
            nullable=True,
            comment="Destination place name snapshot",
        ),
        sa.Column("latitude", sa.Float, nullable=True, comment="Destination latitude"),
        sa.Column("longitude", sa.Float, nullable=True, comment="Destination longitude"),
        sa.Column(
            "action_state",
            postgresql.ENUM(
                "NAVIGATING", "DEPARTED", "ARRIVED", "ABANDONED", "REFLECTED",
                name="action_state_enum",
                create_type=False,
            ),
            nullable=False,
            server_default="NAVIGATING",
            comment="Current action lifecycle state",
        ),
        sa.Column(
            "navigation_opened_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When map navigation was opened",
        ),
        sa.Column(
            "departure_confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When user confirmed departure",
        ),
        sa.Column(
            "arrival_confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When user confirmed arrival",
        ),
        sa.Column(
            "abandoned_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When action was abandoned (auto or manual)",
        ),
        sa.Column(
            "reflected_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When user submitted reflection",
        ),
        sa.Column(
            "metadata_",
            JSONB,
            nullable=True,
            default=None,
            comment="Flexible action metadata (reflection text, etc.)",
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
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("public_id", name="uq_action_sessions_public_id"),
        comment="MBAL action lifecycle sessions",
    )

    op.create_index("idx_action_sessions_user", "action_sessions", ["user_id"])
    op.create_index(
        "idx_action_sessions_emotion_session",
        "action_sessions",
        ["emotion_session_id"],
    )
    op.create_index("idx_action_sessions_state", "action_sessions", ["action_state"])
    op.create_index("idx_action_sessions_created", "action_sessions", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_action_sessions_created", table_name="action_sessions")
    op.drop_index("idx_action_sessions_state", table_name="action_sessions")
    op.drop_index("idx_action_sessions_emotion_session", table_name="action_sessions")
    op.drop_index("idx_action_sessions_user", table_name="action_sessions")
    op.drop_table("action_sessions")
    sa.Enum(name="action_state_enum").drop(op.get_bind(), checkfirst=True)
