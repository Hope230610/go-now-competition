"""Emotion Space Map graph edge models — immutable weighted edges connecting
places, atmospheres, emotions, needs, and scenes."""

from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ImmutableRecordMixin
from app.models.mixins import IDMixin, TimestampMixin


class PlaceAtmosphereEdge(Base, IDMixin, TimestampMixin, ImmutableRecordMixin):
    """Weighted edge linking a place to an atmosphere."""

    __tablename__ = "place_atmosphere_edges"

    __table_args__ = (
        UniqueConstraint("place_id", "atmosphere_id",
                         name="uq_place_atmosphere_edges_pair"),
        Index("idx_place_atmosphere_edges_place", "place_id"),
        Index("idx_place_atmosphere_edges_atmosphere", "atmosphere_id"),
        {"comment": "Weighted edges linking places to atmospheres"},
    )

    place_id: Mapped[int] = mapped_column(
        ForeignKey("places.id", ondelete="CASCADE"),
        nullable=False, index=True,
        comment="FK to places table",
    )
    atmosphere_id: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True,
        comment="Atmosphere identifier",
    )
    weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5,
        comment="Edge weight [0.0, 1.0]",
    )
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="seed",
        comment="Edge source: seed/inferred/feedback",
    )
    explainability_template: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        comment="Chinese explainability template with {{variables}}",
    )

    def __repr__(self) -> str:
        return (f"<PlaceAtmosphereEdge place={self.place_id} "
                f"atmosphere={self.atmosphere_id} w={self.weight}>")


class AtmosphereEmotionEdge(Base, IDMixin, TimestampMixin, ImmutableRecordMixin):
    """Weighted edge linking an atmosphere to an emotion tag."""

    __tablename__ = "atmosphere_emotion_edges"

    __table_args__ = (
        UniqueConstraint("atmosphere_id", "emotion_tag",
                         name="uq_atmosphere_emotion_edges_pair"),
        Index("idx_atmosphere_emotion_edges_atmosphere", "atmosphere_id"),
        Index("idx_atmosphere_emotion_edges_emotion", "emotion_tag"),
        {"comment": "Weighted edges between atmospheres and emotion tags"},
    )

    atmosphere_id: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True,
        comment="Atmosphere identifier",
    )
    emotion_tag: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True,
        comment="Emotion label",
    )
    weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5,
        comment="Edge weight [0.0, 1.0]",
    )
    direction: Mapped[str] = mapped_column(
        String(20), nullable=False, default="neutral",
        comment="Direction: soothes/amplifies/neutral",
    )

    def __repr__(self) -> str:
        return (f"<AtmosphereEmotionEdge {self.atmosphere_id} "
                f"→ {self.emotion_tag} ({self.direction})>")


class EmotionNeedEdge(Base, IDMixin, TimestampMixin, ImmutableRecordMixin):
    """Weighted edge mapping an emotion tag to a need dimension."""

    __tablename__ = "emotion_need_edges"

    __table_args__ = (
        UniqueConstraint("emotion_tag", "need_type",
                         name="uq_emotion_need_edges_pair"),
        Index("idx_emotion_need_edges_emotion", "emotion_tag"),
        Index("idx_emotion_need_edges_need", "need_type"),
        {"comment": "Weighted edges mapping emotions to need dimensions"},
    )

    emotion_tag: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True,
        comment="Emotion label",
    )
    need_type: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True,
        comment="Need type: recovery/exploration/connection/release",
    )
    weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5,
        comment="Edge weight [0.0, 1.0]",
    )

    def __repr__(self) -> str:
        return f"<EmotionNeedEdge {self.emotion_tag} → {self.need_type}>"


class NeedSceneEdge(Base, IDMixin, TimestampMixin, ImmutableRecordMixin):
    """Weighted edge linking a need dimension to a scene."""

    __tablename__ = "need_scene_edges"

    __table_args__ = (
        UniqueConstraint("need_type", "scene_id",
                         name="uq_need_scene_edges_pair"),
        Index("idx_need_scene_edges_need", "need_type"),
        Index("idx_need_scene_edges_scene", "scene_id"),
        {"comment": "Weighted edges linking need dimensions to scenes"},
    )

    need_type: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True,
        comment="Need type: recovery/exploration/connection/release",
    )
    scene_id: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True,
        comment="Scene identifier",
    )
    weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.5,
        comment="Edge weight [0.0, 1.0]",
    )

    def __repr__(self) -> str:
        return f"<NeedSceneEdge {self.need_type} → {self.scene_id}>"
