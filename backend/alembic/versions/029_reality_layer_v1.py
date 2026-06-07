"""Add Reality Layer V1: scenes, place_scenes, behavior_affordances,
emotion_scene_rules, scene_resolution_logs, recommendation_explainability,
and extend places/recommendation_feedback with new columns.

Revision ID: 029_reality_layer_v1
Revises: 028_place_poi_enrichment
Create Date: 2026-05-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "029_reality_layer_v1"
down_revision: Union[str, None] = "028_place_poi_enrichment"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- New tables ---

    # scenes
    op.create_table(
        "scenes",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False,
                  server_default=sa.text("gen_random_uuid()"),
                  comment="Public-facing UUID"),
        sa.Column("scene_id", sa.String(50), nullable=False, comment="Unique scene identifier"),
        sa.Column("name_zh", sa.String(50), nullable=False, comment="Chinese display name"),
        sa.Column("name_en", sa.String(50), nullable=False, comment="English display name"),
        sa.Column("emotional_needs", JSONB, nullable=False, server_default="[]",
                  comment="Array of emotion tags this scene satisfies"),
        sa.Column("energy_requirement", sa.String(20), nullable=False, server_default="'low'",
                  comment="Energy level: low/moderate/high"),
        sa.Column("social_pressure", sa.String(20), nullable=False, server_default="'none'",
                  comment="Social pressure: none/low/moderate/high"),
        sa.Column("expected_duration_minutes", JSONB, nullable=True,
                  comment="Duration range: {min, max}"),
        sa.Column("weather_suitability", JSONB, nullable=False, server_default='["any"]',
                  comment="Weather conditions this scene is suitable for"),
        sa.Column("spatial_type", sa.String(20), nullable=False, server_default="'both'",
                  comment="Spatial preference: indoor/outdoor/both"),
        sa.Column("description", sa.Text, nullable=True, comment="Scene description"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("scene_id", name="uq_scenes_scene_id"),
        sa.UniqueConstraint("public_id", name="uq_scenes_public_id"),
        comment="Emotional-need scene archetypes for emotion-to-place mapping",
    )
    op.create_index("idx_scenes_spatial_type", "scenes", ["spatial_type"])

    # place_scenes
    op.create_table(
        "place_scenes",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("place_id", sa.BigInteger, sa.ForeignKey("places.id", ondelete="CASCADE"),
                  nullable=False, comment="FK to places table"),
        sa.Column("scene_id", sa.String(50), nullable=False,
                  comment="Scene identifier"),
        sa.Column("affinity", sa.Float, nullable=False, server_default="0.5",
                  comment="Place-scene affinity [0.0, 1.0]"),
        sa.Column("source", sa.String(20), nullable=False, server_default="'seed'",
                  comment="Association source: seed/inferred/feedback"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("place_id", "scene_id", name="uq_place_scenes_pair"),
        comment="Place-to-scene association with affinity score",
    )
    op.create_index("idx_place_scenes_place", "place_scenes", ["place_id"])
    op.create_index("idx_place_scenes_scene", "place_scenes", ["scene_id"])

    # behavior_affordances
    op.create_table(
        "behavior_affordances",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("place_id", sa.BigInteger, sa.ForeignKey("places.id", ondelete="CASCADE"),
                  nullable=False, comment="FK to places table"),
        sa.Column("affordance_type", sa.String(30), nullable=False,
                  comment="Behavior type"),
        sa.Column("confidence", sa.Float, nullable=False, server_default="0.8",
                  comment="Confidence [0.0, 1.0]"),
        sa.Column("source", sa.String(20), nullable=False, server_default="'seed'",
                  comment="Source: seed/inferred/feedback"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("place_id", "affordance_type",
                            name="uq_behavior_affordances_pair"),
        comment="Place behavior capabilities for scene matching",
    )
    op.create_index("idx_behavior_affordances_place", "behavior_affordances", ["place_id"])
    op.create_index("idx_behavior_affordances_type", "behavior_affordances", ["affordance_type"])

    # emotion_scene_rules
    op.create_table(
        "emotion_scene_rules",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("emotion_tag", sa.String(30), nullable=False,
                  comment="Emotion label"),
        sa.Column("intensity_min", sa.Float, nullable=False, server_default="0.0",
                  comment="Minimum intensity (0.0-10.0)"),
        sa.Column("intensity_max", sa.Float, nullable=False, server_default="10.0",
                  comment="Maximum intensity (0.0-10.0)"),
        sa.Column("scene_id", sa.String(50), nullable=False,
                  comment="Target scene identifier"),
        sa.Column("base_confidence", sa.Float, nullable=False, server_default="0.5",
                  comment="Base confidence [0.0, 1.0]"),
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0",
                  comment="Weight multiplier [0.0, 2.0]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        comment="Deterministic rules mapping emotions to scenes",
    )
    op.create_index("idx_emotion_scene_rules_tag", "emotion_scene_rules", ["emotion_tag"])
    op.create_index("idx_emotion_scene_rules_scene", "emotion_scene_rules", ["scene_id"])

    # scene_resolution_logs
    op.create_table(
        "scene_resolution_logs",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False,
                  server_default=sa.text("gen_random_uuid()"),
                  comment="Public-facing UUID"),
        sa.Column("session_id", sa.BigInteger,
                  sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
                  nullable=False, comment="FK to emotion_sessions"),
        sa.Column("input_tags", JSONB, nullable=False, server_default="[]",
                  comment="Input emotion tags with intensities"),
        sa.Column("input_confidence", sa.String(10), nullable=True,
                  comment="Emotion analysis confidence level"),
        sa.Column("matched_rules", JSONB, nullable=False, server_default="[]",
                  comment="Rules that matched during resolution"),
        sa.Column("output_candidates", JSONB, nullable=False, server_default="[]",
                  comment="Ranked scene candidates with scores"),
        sa.Column("top_scene_id", sa.String(50), nullable=True,
                  comment="Selected top scene identifier"),
        sa.Column("top_confidence", sa.String(10), nullable=True,
                  comment="Confidence of top scene candidate"),
        sa.Column("low_confidence", sa.Boolean, nullable=False, server_default="false",
                  comment="True if top candidate confidence < 0.3"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint("public_id", name="uq_scene_resolution_logs_public_id"),
        comment="Audit trail for scene resolution decisions",
    )
    op.create_index("idx_scene_resolution_logs_session", "scene_resolution_logs", ["session_id"])
    op.create_index("idx_scene_resolution_logs_low_confidence", "scene_resolution_logs",
                    ["low_confidence"])

    # recommendation_explainability
    op.create_table(
        "recommendation_explainability",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False,
                  server_default=sa.text("gen_random_uuid()"),
                  comment="Public-facing UUID"),
        sa.Column("session_id", sa.BigInteger,
                  sa.ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
                  nullable=False, comment="FK to emotion_sessions"),
        sa.Column("recommendation_item_id", sa.BigInteger,
                  sa.ForeignKey("recommendation_items.id", ondelete="CASCADE"),
                  nullable=False, comment="FK to recommendation_items"),
        sa.Column("scene_resolution_log_id", sa.BigInteger,
                  sa.ForeignKey("scene_resolution_logs.id", ondelete="SET NULL"),
                  nullable=True, comment="FK to scene_resolution_logs"),
        sa.Column("reasoning_chain", JSONB, nullable=False, server_default="{}",
                  comment="Full reasoning chain"),
        sa.Column("rationale_key", sa.String(100), nullable=True,
                  comment="Template key for display"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint("public_id", name="uq_recommendation_explainability_public_id"),
        comment="Audit trail for recommendation reasoning chains",
    )
    op.create_index("idx_recommendation_explainability_session",
                    "recommendation_explainability", ["session_id"])
    op.create_index("idx_recommendation_explainability_item",
                    "recommendation_explainability", ["recommendation_item_id"])
    op.create_index("idx_recommendation_explainability_scene_log",
                    "recommendation_explainability", ["scene_resolution_log_id"])

    # --- Column additions ---

    # places.behavior_affordances
    op.add_column(
        "places",
        sa.Column("behavior_affordances", JSONB, nullable=True, server_default="[]",
                  comment="Behavior types this place supports"),
    )

    # recommendation_feedback.scene_id
    op.add_column(
        "recommendation_feedback",
        sa.Column("scene_id", sa.String(50), nullable=True,
                  comment="Scene identifier from recommendation reasoning"),
    )
    # recommendation_feedback.reasoning_chain
    op.add_column(
        "recommendation_feedback",
        sa.Column("reasoning_chain", JSONB, nullable=True,
                  comment="Reasoning chain from recommendation"),
    )


def downgrade() -> None:
    # Remove columns first
    op.drop_column("recommendation_feedback", "reasoning_chain")
    op.drop_column("recommendation_feedback", "scene_id")
    op.drop_column("places", "behavior_affordances")

    # Drop tables in reverse dependency order
    op.drop_table("recommendation_explainability")
    op.drop_table("scene_resolution_logs")
    op.drop_table("emotion_scene_rules")
    op.drop_table("behavior_affordances")
    op.drop_table("place_scenes")
    op.drop_table("scenes")
