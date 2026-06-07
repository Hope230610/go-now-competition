"""EmotionSnapshot entity — 用户在该会话输入的原始情绪状态 (immutable)."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.enums import InputMethod
from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class EmotionSnapshot(Base, IDMixin, ImmutableMixin):
    """EmotionSnapshot — immutable record of user's raw emotion input.

    This is the "first cause" of the entire recommendation chain.
    Created once, never modified. Captures the raw input and its metadata.

    Does NOT inherit TraceMixin: trace_id lives on EmotionSession.
    Does NOT use TimestampMixin: only created_at via ImmutableMixin.
    """

    __tablename__ = "emotion_snapshots"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_emotion_snapshots_public_id"),
        Index("idx_emotion_snapshots_session", "session_id"),
        {"comment": "Immutable snapshot of user's raw emotion input"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Parent session ID (1:1 with session)",
    )
    raw_input: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Original user input (text/voice_transcript/emoji_combination)",
    )
    input_method: Mapped[InputMethod] = mapped_column(
        Enum(InputMethod, name="input_method", schema="public",
             values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        comment="Input modality: text / voice / emoji",
    )
    language: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        comment="Detected or specified language code (e.g. zh-CN)",
    )
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="Precise timestamp of user input capture",
    )

    # --- Relationships ---

    session: Mapped["EmotionSession"] = relationship(
        "EmotionSession",
        back_populates="emotion_snapshot",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<EmotionSnapshot id={self.id} session_id={self.session_id}>"
