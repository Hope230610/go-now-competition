"""Add places and place_emotions tables for emotion-aware location data.

Revision ID: 007_add_places
Revises: 006_add_session_budget
Create Date: 2026-05-21
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "007_add_places"
down_revision: Union[str, None] = "006_add_session_budget"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "places",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(100), nullable=False, comment="Place name"),
        sa.Column("address", sa.Text, nullable=True, comment="Full address"),
        sa.Column("city", sa.String(30), nullable=False, comment="City"),
        sa.Column("district", sa.String(30), nullable=True, comment="District"),
        sa.Column("latitude", sa.Float, nullable=False, comment="Latitude"),
        sa.Column("longitude", sa.Float, nullable=False, comment="Longitude"),
        sa.Column("place_type", sa.String(30), nullable=False, comment="Place type"),
        sa.Column("avg_stay_minutes", sa.Integer, nullable=True, comment="Average stay minutes"),
        sa.Column("open_hours", postgresql.JSONB, nullable=True, comment="Opening hours"),
        sa.Column("tags", postgresql.JSONB, nullable=True, comment="Free tags"),
        sa.Column("source", sa.String(30), nullable=True, comment="Data source"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now(), nullable=True),
        sa.Index("ix_places_city", "city"),
        sa.Index("ix_places_place_type", "place_type"),
        comment="Real-world places for emotion-aware recommendations",
    )

    op.create_table(
        "place_emotions",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "place_id",
            sa.BigInteger,
            sa.ForeignKey("places.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("emotion_label", sa.String(20), nullable=False, comment="Emotion label"),
        sa.Column("scenario_type", sa.String(30), nullable=False, comment="Scenario type"),
        sa.Column("weight", sa.Numeric(3, 2), nullable=False, comment="Match weight 0.00-1.00"),
        sa.Column("reason", sa.Text, nullable=True, comment="Match reason"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now(), nullable=True),
        sa.Index("ix_place_emotions_place_id", "place_id"),
        sa.Index("ix_place_emotions_emotion_label", "emotion_label"),
        sa.Index("ix_place_emotions_scenario_type", "scenario_type"),
        comment="Place-emotion matching with weights",
    )


def downgrade() -> None:
    op.drop_table("place_emotions")
    op.drop_table("places")
