"""Add route_events, ugc_features, user_preference_profiles tables

Revision ID: 034
Revises: 033
Create Date: 2026-06-06
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "034"
down_revision = "033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- route_events ---
    op.create_table(
        "route_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("route_id", sa.String(100), nullable=False),
        sa.Column(
            "event_type",
            sa.String(30),
            nullable=False,
            comment="route_view/route_select/route_start/poi_arrive/route_complete/route_abort",
        ),
        sa.Column("poi_id", sa.String(100), nullable=True),
        sa.Column("metadata_", JSONB, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_route_events"),
        sa.UniqueConstraint("public_id", name="uq_route_events_public_id"),
    )
    op.create_index("idx_route_events_user", "route_events", ["user_id"])
    op.create_index("idx_route_events_route", "route_events", ["route_id"])
    op.create_index("idx_route_events_type", "route_events", ["event_type"])
    op.create_index("idx_route_events_created", "route_events", ["created_at"])

    # --- ugc_features ---
    op.create_table(
        "ugc_features",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("poi_id", sa.String(100), nullable=False),
        sa.Column("quiet_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("crowd_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("wait_risk", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("solo_friendly", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("date_friendly", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("recovery_value", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column(
            "source",
            sa.String(30),
            nullable=False,
            server_default="llm",
            comment="llm/manual/preset",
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
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ugc_features"),
        sa.UniqueConstraint("public_id", name="uq_ugc_features_public_id"),
        sa.UniqueConstraint("poi_id", name="uq_ugc_features_poi_id"),
    )
    op.create_index("idx_ugc_features_poi", "ugc_features", ["poi_id"])

    # --- user_preference_profiles ---
    op.create_table(
        "user_preference_profiles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "scene_preferences",
            JSONB,
            nullable=False,
            server_default="{}",
            comment="scene_type -> float (0.0-1.0)",
        ),
        sa.Column(
            "tag_preferences",
            JSONB,
            nullable=False,
            server_default="{}",
            comment="poi_tag -> float (0.0-1.0)",
        ),
        sa.Column(
            "constraint_tendencies",
            JSONB,
            nullable=False,
            server_default="{}",
            comment="typical budget/walk/queue preferences",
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
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_preference_profiles"),
        sa.UniqueConstraint(
            "public_id", name="uq_user_preference_profiles_public_id"
        ),
        sa.UniqueConstraint(
            "user_id", name="uq_user_preference_profiles_user_id"
        ),
    )
    op.create_index(
        "idx_user_pref_profiles_user", "user_preference_profiles", ["user_id"]
    )


def downgrade() -> None:
    op.drop_table("user_preference_profiles")
    op.drop_table("ugc_features")
    op.drop_table("route_events")
