"""PlaceScene junction — 场景-地点关联，支持基于场景的地点匹配。

Links places to scenes with an affinity score indicating how well
a place fits a given scene. Used by ScenePlaceMatcher to find
real places that satisfy emotional needs.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin


class PlaceScene(Base, TimestampMixin):
    """PlaceScene — place-to-scene association with affinity score.

    Each record indicates how well a specific place fits a specific scene.
    Affinity ranges from 0.0 (poor fit) to 1.0 (perfect fit).
    Source tracks how the association was created: seed, inferred, or feedback.
    """

    __tablename__ = "place_scenes"

    __table_args__ = (
        UniqueConstraint("place_id", "scene_id", name="uq_place_scenes_pair"),
        Index("idx_place_scenes_place", "place_id"),
        Index("idx_place_scenes_scene", "scene_id"),
        {"comment": "Place-to-scene association with affinity score"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True,
    )
    place_id: Mapped[int] = mapped_column(
        ForeignKey("places.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to places table",
    )
    scene_id: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="Scene identifier (FK to scenes.scene_id)",
    )
    affinity: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5,
        comment="How well this place fits this scene [0.0, 1.0]",
    )
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="seed",
        comment="Association source: seed/inferred/feedback",
    )

    # Relationships
    place = relationship("Place", lazy="select")

    def __repr__(self) -> str:
        return f"<PlaceScene place_id={self.place_id} scene={self.scene_id!r} affinity={self.affinity}>"
