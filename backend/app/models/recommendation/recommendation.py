"""Recommendation entity — 一次完整推荐的结果容器."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.enums import FeedbackStatus, RecommendationStatus
from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class Recommendation(Base, IDMixin, TimestampMixin):
    """Recommendation — container for a complete recommendation result.

    Contains multiple RecommendationItems (place recommendations)
    and an overall MotivationMessage.

    Mutable: status changes through lifecycle (generated → delivered → viewed → acted_on).
    """

    __tablename__ = "recommendations"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_recommendations_public_id"),
        Index("idx_recommendations_user_created", "user_id", text("created_at DESC")),
        Index("idx_recommendations_session", "session_id"),
        Index(
            "idx_recommendations_pending_feedback",
            "created_at",
            postgresql_where="feedback_status = 'pending'",
        ),
        {"comment": "Complete recommendation result per session"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Parent session ID (1:1 with session)",
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="Owner user ID (denormalized for query performance)",
    )
    status: Mapped[RecommendationStatus] = mapped_column(
        Enum(RecommendationStatus, name="recommendation_status", schema="public",
             values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        server_default=RecommendationStatus.GENERATED.value,
        comment="Recommendation lifecycle state",
    )
    feedback_status: Mapped[FeedbackStatus] = mapped_column(
        Enum(FeedbackStatus, name="feedback_status", schema="public",
             values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        server_default=FeedbackStatus.PENDING.value,
        comment="Feedback collection state",
    )
    strategy_used: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Recommendation strategy applied (e.g. emotional_match, scenario_fit)",
    )
    total_items: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="Number of recommendation items generated",
    )
    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when recommendation was delivered to user",
    )
    viewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when user viewed the recommendation",
    )
    acted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when user acted on the recommendation",
    )

    # P2: Behavioral loop fields
    outcome_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Computed outcome score 0.0-1.0 from feedback",
    )
    went_outcome: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
        comment="True=user went out, False=didn't, None=unknown",
    )
    satisfaction: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="User-reported satisfaction 1-5",
    )
    feedback_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when feedback was submitted",
    )
    mood_after: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="Post-action mood: worse/same/better/much_better",
    )

    # --- Relationships ---

    session: Mapped["EmotionSession"] = relationship(
        "EmotionSession",
        back_populates="recommendation",
        lazy="select",
    )
    user: Mapped["User"] = relationship(
        "User",
        lazy="noload",
    )
    items: Mapped[list["RecommendationItem"]] = relationship(
        "RecommendationItem",
        back_populates="recommendation",
        lazy="selectin",
        cascade="save-update, merge",
        order_by="RecommendationItem.ranking_position",
    )
    motivation_message: Mapped["MotivationMessage | None"] = relationship(
        "MotivationMessage",
        back_populates="recommendation",
        uselist=False,
        lazy="joined",
        cascade="save-update, merge",
    )

    def __repr__(self) -> str:
        return f"<Recommendation id={self.id} status={self.status.value}>"
