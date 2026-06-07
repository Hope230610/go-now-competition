"""InteractionLog entity — 全链路事件日志 (immutable, append-only)."""

from sqlalchemy import BigInteger, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class InteractionLog(Base, IDMixin, ImmutableMixin):
    """InteractionLog — append-only event log for full system observability.

    Records every state change and decision in the system.
    High write volume: partitioned by created_at (monthly) in production.

    Event types follow a namespace convention:
    - emotion_input_received
    - emotion_analyzed
    - scenario_built
    - recommendation_generated
    - recommendation_delivered
    - recommendation_viewed
    - behavior_recorded
    - feedback_submitted

    Does NOT inherit TraceMixin: uses its own simpler trace correlation.
    """

    __tablename__ = "interaction_logs"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_interaction_logs_public_id"),
        Index("idx_interaction_logs_session", "session_id"),
        Index("idx_interaction_logs_user", "user_id"),
        Index("idx_interaction_logs_event_type", "event_type"),
        Index("idx_interaction_logs_created", text("created_at DESC")),
        {"comment": "Append-only system event log for full observability"},
    )

    session_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="SET NULL"),
        nullable=True,
        comment="Related session ID (nullable for system-level events)",
    )
    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="Related user ID (nullable for system-level events)",
    )
    trace_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        comment="Trace ID linking this event to a specific request chain",
    )
    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Event type following namespace convention (e.g. emotion_input_received)",
    )
    event_data: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Flexible event payload varying by event_type",
    )
    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="info",
        comment="Event severity: debug / info / warn / error",
    )

    # --- Relationships ---

    session: Mapped["EmotionSession | None"] = relationship(
        "EmotionSession",
        back_populates="interaction_logs",
        lazy="noload",
    )
    user: Mapped["User | None"] = relationship(
        "User",
        lazy="noload",
    )

    def __repr__(self) -> str:
        return (
            f"<InteractionLog id={self.id} "
            f"event={self.event_type!r} "
            f"severity={self.severity!r}>"
        )
