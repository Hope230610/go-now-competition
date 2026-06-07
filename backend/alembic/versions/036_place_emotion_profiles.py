"""Create place_emotion_profiles table

Revision ID: 036
Revises: 035
Create Date: 2026-06-06
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID, ARRAY

revision = "036"
down_revision = "035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "place_emotion_profiles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column(
            "public_id",
            UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("place_id", sa.Text(), nullable=False),
        sa.Column(
            "emotion_scores",
            JSONB,
            nullable=False,
            server_default="{}",
            comment="8-dim: quiet/social/recovery/novelty/energy/nature/foodie/creative (0-1)",
        ),
        sa.Column(
            "recovery_scores",
            JSONB,
            nullable=False,
            server_default="{}",
            comment="5-dim: one score per RecoveryGoal (0-1)",
        ),
        sa.Column(
            "scene_tags",
            ARRAY(sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column(
            "source",
            sa.Text(),
            nullable=False,
            server_default="llm_generated",
            comment="llm_generated/rule_based/manual",
        ),
        sa.Column(
            "confidence",
            sa.Float(),
            nullable=False,
            server_default="0.5",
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
        sa.PrimaryKeyConstraint("id", name="pk_place_emotion_profiles"),
        sa.UniqueConstraint("public_id", name="uq_place_emotion_profiles_public_id"),
        sa.UniqueConstraint("place_id", name="uq_place_emotion_profiles_place_id"),
    )
    op.create_index(
        "idx_place_emotion_profiles_place",
        "place_emotion_profiles",
        ["place_id"],
    )


def downgrade() -> None:
    op.drop_table("place_emotion_profiles")
