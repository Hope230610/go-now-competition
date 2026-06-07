"""RecommendationExplainability — 推荐解释审计日志。

Stores the complete reasoning chain for every recommendation for
audit and analytics. Links session, recommendation item, and
scene resolution log for full traceability.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class RecommendationExplainability(Base, IDMixin, ImmutableMixin):
    """RecommendationExplainability — audit trail for recommendation reasoning.

    Captures the full reasoning chain: emotion → scene → place,
    enabling analytics on which scenes and rationale templates
    produce the best user outcomes.
    """

    __tablename__ = "recommendation_explainability"

    __table_args__ = (
        Index("idx_recommendation_explainability_session", "session_id"),
        Index("idx_recommendation_explainability_item", "recommendation_item_id"),
        Index("idx_recommendation_explainability_scene_log", "scene_resolution_log_id"),
        {"comment": "Audit trail for recommendation reasoning chains"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to emotion_sessions",
    )
    recommendation_item_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendation_items.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to recommendation_items",
    )
    scene_resolution_log_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("scene_resolution_logs.id", ondelete="SET NULL"),
        nullable=True,
        comment="FK to scene_resolution_logs (nullable for backward compat)",
    )
    reasoning_chain: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict,
        comment="Full reasoning chain: {emotion_tags, scene_id, scene_name, match_score, rationale_key}",
    )
    rationale_key: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="Template key for display (e.g. fatigue_to_quiet_recovery)",
    )

    # Relationships
    scene_resolution_log = relationship("SceneResolutionLog", lazy="select")

    def __repr__(self) -> str:
        return (
            f"<RecommendationExplainability item={self.recommendation_item_id} "
            f"rationale={self.rationale_key!r}>"
        )
