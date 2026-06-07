"""Add rating, price_level, popularity_score to places

Revision ID: 033
Revises: 032
Create Date: 2026-06-06
"""

from alembic import op
import sqlalchemy as sa

revision = "033"
down_revision = "032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "places",
        sa.Column(
            "rating",
            sa.Float(),
            nullable=True,
            comment="POI rating from source API (1.0-5.0)",
        ),
    )
    op.add_column(
        "places",
        sa.Column(
            "price_level",
            sa.String(5),
            nullable=True,
            comment="Normalized price level: $/$$/$$$",
        ),
    )
    op.add_column(
        "places",
        sa.Column(
            "popularity_score",
            sa.Float(),
            nullable=True,
            comment="Popularity score 0.0-1.0 derived from rating and footfall",
        ),
    )


def downgrade() -> None:
    op.drop_column("places", "popularity_score")
    op.drop_column("places", "price_level")
    op.drop_column("places", "rating")
