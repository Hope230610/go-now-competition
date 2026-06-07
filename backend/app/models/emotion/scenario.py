"""Scenario entity — 当前推荐所处的上下文场景 (immutable)."""

from sqlalchemy import BigInteger, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class Scenario(Base, IDMixin, ImmutableMixin):
    """Scenario — context snapshot for the current recommendation.

    Built dynamically per session from rule engine + external data:
    time, weather, location type, social context.

    Immutable: the scenario used for a recommendation must be preserved
    exactly to enable reproducibility and A/B test comparison.

    matched_rules JSONB records which ScenarioRules were triggered.
    """

    __tablename__ = "scenarios"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_scenarios_public_id"),
        Index("idx_scenarios_session", "session_id"),
        {"comment": "Immutable scenario context snapshot for a recommendation"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Parent session ID (1:1 with session)",
    )
    scenario_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Classified scenario type (e.g. solo_evening, rainy_afternoon)",
    )
    scenario_context: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Composite context: time_of_day, weather, location_type, etc.",
    )
    matched_rules: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Matched ScenarioRule IDs and codes",
    )
    recommendation_strategy: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Selected recommendation strategy based on matched rules",
    )
    strategy_reasoning: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        comment="Human-readable explanation of why this strategy was selected",
    )
    context_confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Confidence in scenario classification [0.0, 1.0]",
    )

    # --- Relationships ---

    session: Mapped["EmotionSession"] = relationship(
        "EmotionSession",
        back_populates="scenario",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<Scenario id={self.id} type={self.scenario_type!r}>"
