"""Add route_plans and route_stops tables for Route Plan persistence

Revision ID: 037
Revises: 036
Create Date: 2026-06-07
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "037"
down_revision = "036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- route_plans ---
    op.create_table(
        "route_plans",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_session_id", sa.String(100), nullable=False),
        sa.Column("emotion_state", JSONB, nullable=False, server_default="{}"),
        sa.Column("constraint_json", JSONB, nullable=False, server_default="{}"),
        sa.Column("tradeoff_labels_json", JSONB, nullable=True),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="active",
            comment="active/completed/abandoned",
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
        sa.PrimaryKeyConstraint("id", name="pk_route_plans"),
        sa.UniqueConstraint("public_id", name="uq_route_plans_public_id"),
    )
    op.create_index(
        "idx_route_plans_session_created",
        "route_plans",
        ["user_session_id", "created_at"],
    )

    # --- route_stops ---
    op.create_table(
        "route_stops",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("route_plan_id", sa.BigInteger(), nullable=False),
        sa.Column("poi_id", sa.String(100), nullable=False),
        sa.Column("stop_order", sa.Integer(), nullable=False),
        sa.Column(
            "arrival_time",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Estimated arrival time at this stop",
        ),
        sa.Column(
            "dwell_minutes",
            sa.Integer(),
            nullable=False,
            server_default="30",
            comment="Recommended dwell time in minutes",
        ),
        sa.Column(
            "transport_mode",
            sa.String(20),
            nullable=True,
            server_default="walking",
            comment="walking/driving/transit to next stop",
        ),
        sa.Column(
            "leg_duration_seconds",
            sa.Integer(),
            nullable=True,
            comment="Travel time to next stop in seconds (from Amap)",
        ),
        sa.Column(
            "is_completed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "skipped_reason",
            sa.String(100),
            nullable=True,
            comment="Reason for skipping this stop",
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
        sa.PrimaryKeyConstraint("id", name="pk_route_stops"),
        sa.UniqueConstraint("public_id", name="uq_route_stops_public_id"),
        sa.ForeignKeyConstraint(
            ["route_plan_id"],
            ["route_plans.id"],
            name="fk_route_stops_route_plan",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "idx_route_stops_plan_order",
        "route_stops",
        ["route_plan_id", "stop_order"],
    )


def downgrade() -> None:
    op.drop_table("route_stops")
    op.drop_table("route_plans")
