"""Scene entity — 结构化场景中间层，连接情绪与真实地点。

Scenes are emotional-need archetypes (e.g., "安静恢复", "轻松漫步") that bridge
the gap between emotion analysis and place selection. Each scene defines what kind
of space a user needs given their current emotional state.
"""

from __future__ import annotations

from sqlalchemy import Float, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class Scene(Base, IDMixin, TimestampMixin):
    """Scene — structured emotional-need archetype.

    Each scene defines: which emotions it satisfies, energy/social requirements,
    expected duration, weather suitability, and indoor/outdoor preference.

    Scenes are the deterministic bridge between emotion analysis and place selection.
    """

    __tablename__ = "scenes"

    __table_args__ = (
        UniqueConstraint("scene_id", name="uq_scenes_scene_id"),
        Index("idx_scenes_spatial_type", "spatial_type"),
        {"comment": "Emotional-need scene archetypes for emotion-to-place mapping"},
    )

    scene_id: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="Unique scene identifier (e.g. quiet_recovery, gentle_walk)",
    )
    name_zh: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="Chinese display name",
    )
    name_en: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="English display name",
    )
    emotional_needs: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list,
        comment="Array of emotion tags this scene satisfies",
    )
    energy_requirement: Mapped[str] = mapped_column(
        String(20), nullable=False, default="low",
        comment="Energy level required: low/moderate/high",
    )
    social_pressure: Mapped[str] = mapped_column(
        String(20), nullable=False, default="none",
        comment="Social pressure level: none/low/moderate/high",
    )
    expected_duration_minutes: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment="Expected duration range: {min: int, max: int}",
    )
    weather_suitability: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=lambda: ["any"],
        comment="Weather conditions this scene is suitable for",
    )
    spatial_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="both",
        comment="Spatial preference: indoor/outdoor/both",
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        comment="Scene description for documentation",
    )
    atmosphere_requirements: Mapped[list | None] = mapped_column(
        JSONB, nullable=True,
        comment="Array of atmosphere group names this scene requires",
    )
    need_dimensions: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True,
        comment='{"recovery": float, "exploration": float, "connection": float, "release": float}',
    )
    archetype_id: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        comment="Bridge to space_archetypes.yaml ID",
    )

    def __repr__(self) -> str:
        return f"<Scene {self.scene_id} {self.name_zh!r}>"
