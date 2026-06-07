"""Add user_collections table for POI bookmarks.

Revision ID: 009_user_collection
Revises: 008_add_multi_city
Create Date: 2026-05-22
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "009_user_collection"
down_revision: Union[str, None] = "008_add_multi_city"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_collections",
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
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "place_id",
            sa.BigInteger,
            sa.ForeignKey("places.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.BigInteger,
            sa.ForeignKey("emotion_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "collected_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "soft_deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            default=None,
        ),
        sa.UniqueConstraint(
            "user_id",
            "place_id",
            name="uq_user_collections_user_place",
        ),
        sa.Index(
            "idx_user_collections_active",
            "user_id",
            "place_id",
            postgresql_where="soft_deleted_at IS NULL",
        ),
        sa.Index("idx_user_collections_user_id", "user_id"),
        comment="User-collected places — lightweight bookmarks",
    )


def downgrade() -> None:
    op.drop_table("user_collections")
