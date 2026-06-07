"""EmotionSession entity — 一次完整的「从情绪输入到推荐输出」的事务单元."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.enums import SessionStatus
from app.models.base import Base
from app.models.mixins import IDMixin, TraceMixin


class EmotionSession(Base, IDMixin, TraceMixin):
    """EmotionSession — the core transaction entity.

    One session = one complete cycle from emotion input to recommendation output.
    This is NOT a chat session — it is a single decision request lifecycle.

    Lifecycle: created → analyzing → reasoning → generating → completed / failed

    Inherits TraceMixin for full-chain observability.
    Does NOT use TimestampMixin: uses explicit timestamps per lifecycle stage.
    """

    __tablename__ = "emotion_sessions"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_emotion_sessions_public_id"),
        Index("idx_emotion_sessions_user_created", "user_id", text("started_at DESC")),
        Index(
            "idx_emotion_sessions_active",
            "started_at",
            postgresql_where="status NOT IN ('completed', 'failed')",
        ),
        Index("idx_emotion_sessions_trace_id", "trace_id"),
        {"comment": "Core transaction entity — one complete emotion-to-recommendation cycle"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Owner user ID",
    )
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus, name="session_status", schema="public",
             values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        server_default=SessionStatus.CREATED.value,
        comment="Session lifecycle state",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="Session creation timestamp",
    )
    analyzed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when emotion analysis completed",
    )
    reasoned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when scenario reasoning completed",
    )
    generated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when recommendation generation completed",
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when session completed or failed",
    )
    error_message: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        comment="Error message if session failed",
    )

    # Budget tracking
    llm_call_count: Mapped[int] = mapped_column(
        nullable=False,
        server_default="0",
        comment="Number of LLM calls made in this session",
    )
    budget_exceeded: Mapped[bool] = mapped_column(
        nullable=False,
        server_default="false",
        comment="True when session LLM budget was exceeded",
    )

    # Experiment tracking
    experiment_context: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Experiment context: {experiment_id, variant, memory_injected, memory_surface}",
    )

    # --- Relationships ---

    user: Mapped["User"] = relationship(
        "User",
        back_populates="emotion_sessions",
        lazy="select",
    )
    emotion_snapshot: Mapped["EmotionSnapshot | None"] = relationship(
        "EmotionSnapshot",
        back_populates="session",
        uselist=False,
        lazy="joined",
        cascade="save-update, merge",
    )
    emotion_analysis: Mapped["EmotionAnalysis | None"] = relationship(
        "EmotionAnalysis",
        back_populates="session",
        uselist=False,
        lazy="joined",
        cascade="save-update, merge",
    )
    scenario: Mapped["Scenario | None"] = relationship(
        "Scenario",
        back_populates="session",
        uselist=False,
        lazy="joined",
        cascade="save-update, merge",
    )
    recommendation: Mapped["Recommendation | None"] = relationship(
        "Recommendation",
        back_populates="session",
        uselist=False,
        lazy="joined",
        cascade="save-update, merge",
    )
    reasoning_traces: Mapped[list["AIReasoningTrace"]] = relationship(
        "AIReasoningTrace",
        back_populates="session",
        lazy="select",
        cascade="save-update, merge",
    )
    interaction_logs: Mapped[list["InteractionLog"]] = relationship(
        "InteractionLog",
        back_populates="session",
        lazy="noload",
        cascade="save-update, merge",
    )

    def __repr__(self) -> str:
        return f"<EmotionSession id={self.id} status={self.status.value}>"
