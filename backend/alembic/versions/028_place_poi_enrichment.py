"""Add photo_urls, atmosphere_summary, poi_category to places table.

Revision ID: 028_place_poi_enrichment
Revises: 027_pseudo_reality_signals
Create Date: 2026-05-29
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "028_place_poi_enrichment"
down_revision: Union[str, None] = "027_pseudo_reality_signals"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "places",
        sa.Column("photo_urls", JSONB, nullable=True, server_default="[]",
                  comment="List of photo URLs for this place"),
    )
    op.add_column(
        "places",
        sa.Column("atmosphere_summary", sa.Text(), nullable=True,
                  comment="1-2 sentence atmosphere description in Chinese"),
    )
    op.add_column(
        "places",
        sa.Column("poi_category", sa.String(50), nullable=True,
                  comment="Amap POI category (e.g. 咖啡厅, 风景名胜)"),
    )


def downgrade() -> None:
    op.drop_column("places", "poi_category")
    op.drop_column("places", "atmosphere_summary")
    op.drop_column("places", "photo_urls")
