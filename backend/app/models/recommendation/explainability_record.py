"""ExplainabilityRecord entity — 推荐的推理依据 (immutable)."""

from sqlalchemy import BigInteger, Float, ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class ExplainabilityRecord(Base, IDMixin, ImmutableMixin):
    """ExplainabilityRecord — complete reasoning basis for a recommendation item.

    Core requirement for AI Explainability:
    "Why was this place recommended for this user's current emotion?"

    Contains:
    - Emotion-reason mapping
    - Scenario-reason mapping
    - Distance considerations
    - Historical preference references

    Immutable: once generated, the explanation must remain unchanged
    for audit and reproducibility.
    """

    __tablename__ = "explainability_records"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_explainability_records_public_id"),
        Index("idx_explainability_records_item", "recommendation_item_id"),
        {"comment": "Immutable explainability record for a recommendation item"},
    )

    recommendation_item_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendation_items.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Parent recommendation item ID (1:1 with item)",
    )
    emotion_reasoning: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Why this place matches the user's detected emotion",
    )
    scenario_reasoning: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Why this place fits the current scenario context",
    )
    emotion_match_detail: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Structured detail of emotion-to-place matching",
    )
    scenario_match_detail: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Structured detail of scenario-to-place matching",
    )
    distance_factor: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Distance adjustment factor [0.0, 1.0] (1.0 = closest)",
    )
    historical_reference: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Reference to user's historical preferences (if any)",
    )

    # --- Relationships ---

    recommendation_item: Mapped["RecommendationItem"] = relationship(
        "RecommendationItem",
        back_populates="explainability_record",
        lazy="select",
    )

    def __repr__(self) -> str:
        return (
            f"<ExplainabilityRecord id={self.id} "
            f"item_id={self.recommendation_item_id}>"
        )
