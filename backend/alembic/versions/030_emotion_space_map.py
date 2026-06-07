"""Add Emotion Space Map: atmospheres, scene_archetype_bridge, place_atmosphere_edges,
atmosphere_emotion_edges, emotion_need_edges, need_scene_edges, scoring_weight_config,
and extend places/scenes with new columns.

Revision ID: 030_emotion_space_map
Revises: 029_reality_layer_v1
Create Date: 2026-05-30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "030_emotion_space_map"
down_revision: Union[str, None] = "029_reality_layer_v1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- New enum types ---

    atmosphere_group = sa.Enum(
        "safety", "release", "exploration", "connection", "observation",
        name="atmosphere_group_enum",
        create_type=True,
    )
    atmosphere_group.create(op.get_bind(), checkfirst=True)

    bridge_mapping_type = sa.Enum(
        "direct", "partial", "inferred",
        name="bridge_mapping_type_enum",
        create_type=True,
    )
    bridge_mapping_type.create(op.get_bind(), checkfirst=True)

    edge_direction = sa.Enum(
        "soothes", "amplifies", "neutral",
        name="edge_direction_enum",
        create_type=True,
    )
    edge_direction.create(op.get_bind(), checkfirst=True)

    edge_source = sa.Enum(
        "seed", "inferred", "feedback",
        name="edge_source_enum",
        create_type=True,
    )
    edge_source.create(op.get_bind(), checkfirst=True)

    # --- New tables ---

    # atmospheres
    op.create_table(
        "atmospheres",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("public_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False,
                  server_default=sa.text("gen_random_uuid()"),
                  comment="Public-facing UUID"),
        sa.Column("atmosphere_id", sa.String(50), nullable=False,
                  comment="Unique atmosphere identifier, e.g. safety_quiet"),
        sa.Column("group", atmosphere_group, nullable=False,
                  comment="Atmosphere group category"),
        sa.Column("name_zh", sa.String(50), nullable=False,
                  comment="Chinese display name"),
        sa.Column("name_en", sa.String(50), nullable=False,
                  comment="English display name"),
        sa.Column("valence_affinity", sa.Float, nullable=False, server_default="0.0",
                  comment="Valence affinity [-1.0, 1.0]"),
        sa.Column("arousal_range", JSONB, nullable=True,
                  comment="Arousal range: {min: float, max: float}"),
        sa.Column("description", sa.Text, nullable=True,
                  comment="Atmosphere description"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("atmosphere_id", name="uq_atmospheres_atmosphere_id"),
        sa.CheckConstraint(
            "valence_affinity BETWEEN -1.0 AND 1.0",
            name="ck_atmospheres_valence_affinity_range",
        ),
        comment="Atmosphere nodes for emotion-space graph mapping",
    )
    op.create_index("idx_atmospheres_group", "atmospheres", ["group"])

    # scene_archetype_bridge
    op.create_table(
        "scene_archetype_bridge",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("scene_id", sa.String(50), nullable=False,
                  comment="Scene identifier"),
        sa.Column("archetype_id", sa.String(50), nullable=False,
                  comment="Space archetype identifier"),
        sa.Column("coverage", sa.Float, nullable=False, server_default="0.5",
                  comment="Archetype coverage [0.0, 1.0]"),
        sa.Column("mapping_type", bridge_mapping_type, nullable=False,
                  server_default="'direct'",
                  comment="Mapping type: direct/partial/inferred"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint("scene_id", "archetype_id",
                            name="uq_scene_archetype_bridge_pair"),
        comment="Bridge between scenes and space archetypes",
    )
    op.create_index("idx_scene_archetype_bridge_scene", "scene_archetype_bridge", ["scene_id"])
    op.create_index("idx_scene_archetype_bridge_archetype", "scene_archetype_bridge",
                    ["archetype_id"])

    # place_atmosphere_edges
    op.create_table(
        "place_atmosphere_edges",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("place_id", sa.BigInteger, sa.ForeignKey("places.id", ondelete="CASCADE"),
                  nullable=False, comment="FK to places table"),
        sa.Column("atmosphere_id", sa.String(50), nullable=False,
                  comment="Atmosphere identifier"),
        sa.Column("weight", sa.Float, nullable=False, server_default="0.5",
                  comment="Edge weight [0.0, 1.0]"),
        sa.Column("source", edge_source, nullable=False, server_default="'seed'",
                  comment="Edge source: seed/inferred/feedback"),
        sa.Column("explainability_template", sa.Text, nullable=True,
                  comment="Chinese explainability template with {{variables}}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("place_id", "atmosphere_id",
                            name="uq_place_atmosphere_edges_pair"),
        sa.CheckConstraint(
            "weight BETWEEN 0.0 AND 1.0",
            name="ck_place_atmosphere_edges_weight_range",
        ),
        comment="Weighted edges linking places to atmospheres",
    )
    op.create_index("idx_place_atmosphere_edges_place", "place_atmosphere_edges", ["place_id"])
    op.create_index("idx_place_atmosphere_edges_atmosphere", "place_atmosphere_edges",
                    ["atmosphere_id"])

    # atmosphere_emotion_edges
    op.create_table(
        "atmosphere_emotion_edges",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("atmosphere_id", sa.String(50), nullable=False,
                  comment="Atmosphere identifier"),
        sa.Column("emotion_tag", sa.String(30), nullable=False,
                  comment="Emotion label"),
        sa.Column("weight", sa.Float, nullable=False, server_default="0.5",
                  comment="Edge weight [0.0, 1.0]"),
        sa.Column("direction", edge_direction, nullable=False, server_default="'neutral'",
                  comment="Direction: soothes/amplifies/neutral"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("atmosphere_id", "emotion_tag",
                            name="uq_atmosphere_emotion_edges_pair"),
        sa.CheckConstraint(
            "weight BETWEEN 0.0 AND 1.0",
            name="ck_atmosphere_emotion_edges_weight_range",
        ),
        comment="Weighted edges between atmospheres and emotion tags",
    )
    op.create_index("idx_atmosphere_emotion_edges_atmosphere", "atmosphere_emotion_edges",
                    ["atmosphere_id"])
    op.create_index("idx_atmosphere_emotion_edges_emotion", "atmosphere_emotion_edges",
                    ["emotion_tag"])

    # emotion_need_edges
    op.create_table(
        "emotion_need_edges",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("emotion_tag", sa.String(30), nullable=False,
                  comment="Emotion label"),
        sa.Column("need_type", sa.String(20), nullable=False,
                  comment="Need type: recovery/exploration/connection/release"),
        sa.Column("weight", sa.Float, nullable=False, server_default="0.5",
                  comment="Edge weight [0.0, 1.0]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("emotion_tag", "need_type",
                            name="uq_emotion_need_edges_pair"),
        sa.CheckConstraint(
            "weight BETWEEN 0.0 AND 1.0",
            name="ck_emotion_need_edges_weight_range",
        ),
        sa.CheckConstraint(
            "need_type IN ('recovery', 'exploration', 'connection', 'release')",
            name="ck_emotion_need_edges_need_type_valid",
        ),
        comment="Weighted edges mapping emotions to need dimensions",
    )
    op.create_index("idx_emotion_need_edges_emotion", "emotion_need_edges", ["emotion_tag"])
    op.create_index("idx_emotion_need_edges_need", "emotion_need_edges", ["need_type"])

    # need_scene_edges
    op.create_table(
        "need_scene_edges",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("need_type", sa.String(20), nullable=False,
                  comment="Need type: recovery/exploration/connection/release"),
        sa.Column("scene_id", sa.String(50), nullable=False,
                  comment="Scene identifier"),
        sa.Column("weight", sa.Float, nullable=False, server_default="0.5",
                  comment="Edge weight [0.0, 1.0]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("need_type", "scene_id",
                            name="uq_need_scene_edges_pair"),
        sa.CheckConstraint(
            "weight BETWEEN 0.0 AND 1.0",
            name="ck_need_scene_edges_weight_range",
        ),
        sa.CheckConstraint(
            "need_type IN ('recovery', 'exploration', 'connection', 'release')",
            name="ck_need_scene_edges_need_type_valid",
        ),
        comment="Weighted edges linking need dimensions to scenes",
    )
    op.create_index("idx_need_scene_edges_need", "need_scene_edges", ["need_type"])
    op.create_index("idx_need_scene_edges_scene", "need_scene_edges", ["scene_id"])

    # scoring_weight_config
    op.create_table(
        "scoring_weight_config",
        sa.Column("dimension", sa.String(30), primary_key=True,
                  comment="Scoring dimension, e.g. affinity/need_match/atmosphere_fit"),
        sa.Column("weight", sa.Float, nullable=False,
                  comment="Weight value between min_bound and max_bound"),
        sa.Column("min_bound", sa.Float, nullable=False, server_default="0.05",
                  comment="Minimum allowed weight"),
        sa.Column("max_bound", sa.Float, nullable=False, server_default="0.40",
                  comment="Maximum allowed weight"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by", sa.String(100), nullable=True,
                  comment="Who last updated this config"),
        sa.CheckConstraint(
            "weight BETWEEN min_bound AND max_bound",
            name="ck_scoring_weight_config_weight_bounds",
        ),
        comment="Scoring dimension weights for recommendation ranking",
    )

    # --- Column additions ---

    # places.atmosphere_id
    op.add_column(
        "places",
        sa.Column("atmosphere_id", sa.String(50), nullable=True,
                  comment="Primary atmosphere identifier (soft reference to atmospheres.atmosphere_id)"),
    )

    # places.need_scores
    op.add_column(
        "places",
        sa.Column("need_scores", JSONB, nullable=True,
                  comment="Need dimension scores: {recovery, exploration, connection, release}"),
    )

    # scenes.atmosphere_requirements
    op.add_column(
        "scenes",
        sa.Column("atmosphere_requirements", JSONB, nullable=True,
                  comment="Array of required atmosphere group names"),
    )

    # scenes.need_dimensions
    op.add_column(
        "scenes",
        sa.Column("need_dimensions", JSONB, nullable=True,
                  comment="Need dimension weights: {recovery, exploration, connection, release}"),
    )

    # scenes.archetype_id
    op.add_column(
        "scenes",
        sa.Column("archetype_id", sa.String(50), nullable=True,
                  comment="Bridge to space_archetypes.yaml"),
    )


def downgrade() -> None:
    # Remove columns first
    op.drop_column("scenes", "archetype_id")
    op.drop_column("scenes", "need_dimensions")
    op.drop_column("scenes", "atmosphere_requirements")
    op.drop_column("places", "need_scores")
    op.drop_column("places", "atmosphere_id")

    # Drop tables in reverse dependency order
    op.drop_table("scoring_weight_config")
    op.drop_table("need_scene_edges")
    op.drop_table("emotion_need_edges")
    op.drop_table("atmosphere_emotion_edges")
    op.drop_table("place_atmosphere_edges")
    op.drop_table("scene_archetype_bridge")
    op.drop_table("atmospheres")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS edge_source_enum")
    op.execute("DROP TYPE IF EXISTS edge_direction_enum")
    op.execute("DROP TYPE IF EXISTS bridge_mapping_type_enum")
    op.execute("DROP TYPE IF EXISTS atmosphere_group_enum")
