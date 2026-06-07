"""Scene-Archetype Bridge — maps scene_ids to archetype_ids from space_archetypes.yaml."""

from __future__ import annotations

from sqlalchemy import Float, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class SceneArchetypeBridge(Base, IDMixin, TimestampMixin):
    """Bridge between DB scene_ids and YAML archetype_ids."""

    __tablename__ = "scene_archetype_bridge"

    __table_args__ = (
        UniqueConstraint("scene_id", "archetype_id",
                         name="uq_scene_archetype_bridge_pair"),
        Index("idx_scene_archetype_bridge_scene", "scene_id"),
        Index("idx_scene_archetype_bridge_archetype", "archetype_id"),
        {"comment": "Bridge between scenes and space archetypes"},
    )

    scene_id: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True,
        comment="Scene identifier",
    )
    archetype_id: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True,
        comment="Space archetype identifier from space_archetypes.yaml",
    )
    coverage: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5,
        comment="Conceptual overlap [0.0, 1.0]",
    )
    mapping_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="direct",
        comment="Mapping type: direct/partial/inferred",
    )

    def __repr__(self) -> str:
        return (f"<SceneArchetypeBridge {self.scene_id} "
                f"↔ {self.archetype_id} ({self.coverage})>")
