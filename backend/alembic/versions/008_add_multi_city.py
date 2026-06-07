"""Add cities table, multi-city fields to places, distance decay to place_emotions.

Revision ID: 008_add_multi_city
Revises: 007_add_places
Create Date: 2026-05-22
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "008_add_multi_city"
down_revision: Union[str, None] = "007_add_places"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create cities table
    op.create_table(
        "cities",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column(
            "public_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(30), nullable=False, unique=True, comment="City name (Chinese)"),
        sa.Column("name_en", sa.String(50), nullable=False, comment="City name (English)"),
        sa.Column("center_lat", sa.Float, nullable=False, comment="City center latitude"),
        sa.Column("center_lng", sa.Float, nullable=False, comment="City center longitude"),
        sa.Column("default_radius_km", sa.Float, nullable=False, server_default="5.0", comment="Default search radius in km"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true", comment="Whether city is active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), onupdate=sa.func.now(), nullable=True),
        comment="City configuration for multi-city POI support",
    )

    # 2. Seed Shanghai and Beijing
    op.execute("""
        INSERT INTO cities (name, name_en, center_lat, center_lng, default_radius_km, is_active)
        VALUES
            ('上海', 'Shanghai', 31.23, 121.47, 5.0, true),
            ('北京', 'Beijing', 39.90, 116.40, 5.0, true)
    """)

    # 3. Add new columns to places
    op.add_column("places", sa.Column("city_id", sa.BigInteger, sa.ForeignKey("cities.id", ondelete="SET NULL"), nullable=True, comment="FK to cities table"))
    op.add_column("places", sa.Column("poi_source", sa.String(20), nullable=True, comment="POI data source (seed/amap/google)"))
    op.add_column("places", sa.Column("poi_source_id", sa.String(100), nullable=True, comment="External POI ID from source API"))
    op.add_column("places", sa.Column("geofence_radius", sa.Float, nullable=True, comment="Geofence radius in meters"))
    op.create_index("ix_places_city_id", "places", ["city_id"])

    # 4. Migrate existing seed places to Shanghai
    op.execute("""
        UPDATE places SET city_id = (SELECT id FROM cities WHERE name = '上海')
        WHERE city_id IS NULL
    """)

    # 5. Add distance_decay_factor to place_emotions
    op.add_column("place_emotions", sa.Column("distance_decay_factor", sa.Float, nullable=False, server_default="1.0", comment="Distance decay factor 0.0-1.0"))


def downgrade() -> None:
    op.drop_column("place_emotions", "distance_decay_factor")
    op.drop_index("ix_places_city_id", table_name="places")
    op.drop_column("places", "geofence_radius")
    op.drop_column("places", "poi_source_id")
    op.drop_column("places", "poi_source")
    op.drop_column("places", "city_id")
    op.drop_table("cities")
