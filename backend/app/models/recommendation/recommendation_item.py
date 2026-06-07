"""RecommendationItem entity — 单个推荐的具体内容 (immutable)."""

from sqlalchemy import BigInteger, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class RecommendationItem(Base, IDMixin, ImmutableMixin):
    """RecommendationItem — a single place recommendation within a Recommendation.

    Each item includes: which place, why it was recommended,
    how well it matches the user's emotion, and confidence scores.

    Immutable: the recommendation item is a snapshot at generation time.
    """

    __tablename__ = "recommendation_items"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_recommendation_items_public_id"),
        Index("idx_recommendation_items_recommendation", "recommendation_id"),
        Index("idx_recommendation_items_place", "place_id"),
        {"comment": "Single place recommendation within a Recommendation"},
    )

    recommendation_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendations.id", ondelete="CASCADE"),
        nullable=False,
        comment="Parent recommendation ID",
    )
    place_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="Recommended place ID (FK to places table, added in P2)",
    )
    ranking_position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Position in recommendation list (1-indexed)",
    )
    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="AI-generated reason for this recommendation",
    )
    emotion_match_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="How well this place matches the user's emotion [0.0, 1.0]",
    )
    scenario_fit_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="How well this place fits the current scenario [0.0, 1.0]",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Overall confidence in this recommendation [0.0, 1.0]",
    )
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata",
        JSONB,
        nullable=True,
        comment="Additional scoring and ranking metadata",
    )

    # --- Relationships ---

    recommendation: Mapped["Recommendation"] = relationship(
        "Recommendation",
        back_populates="items",
        lazy="select",
    )
    explainability_record: Mapped["ExplainabilityRecord | None"] = relationship(
        "ExplainabilityRecord",
        back_populates="recommendation_item",
        uselist=False,
        lazy="joined",
        cascade="save-update, merge",
    )

    def __repr__(self) -> str:
        return (
            f"<RecommendationItem id={self.id} "
            f"place_id={self.place_id} "
            f"rank={self.ranking_position}>"
        )
