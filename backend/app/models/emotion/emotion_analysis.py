"""EmotionAnalysis entity — AI 对原始情绪输入的结构化分析结果 (immutable)."""

from sqlalchemy import BigInteger, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class EmotionAnalysis(Base, IDMixin, ImmutableMixin):
    """EmotionAnalysis — structured AI output for emotion recognition.

    Contains the AI's interpretation of the user's raw emotion input:
    primary/secondary emotion, intensity, valence, arousal,
    potential needs, and stress indicators.

    Immutable: once the AI produces this analysis, it is fixed.
    Schema version tracked in analysis_result JSONB for forward compatibility.

    Does NOT inherit TraceMixin: trace_id lives on EmotionSession.
    """

    __tablename__ = "emotion_analyses"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_emotion_analyses_public_id"),
        Index("idx_emotion_analyses_session", "session_id"),
        Index(
            "idx_emotion_analyses_primary_emotion",
            "primary_emotion",
        ),
        {"comment": "Immutable AI emotion analysis result per session"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Parent session ID (1:1 with session)",
    )
    primary_emotion: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Primary emotion label (e.g. lonely, anxious, bored)",
    )
    primary_emotion_label: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Human-readable primary emotion name",
    )
    secondary_emotion: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Secondary emotion label (nullable if single emotion detected)",
    )
    secondary_emotion_label: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Human-readable secondary emotion name",
    )
    intensity: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Emotion intensity score [0.0, 1.0]",
    )
    valence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Valence score [-1.0, 1.0] (negative=unpleasant, positive=pleasant)",
    )
    arousal: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Arousal score [0.0, 1.0] (low=calm, high=excited)",
    )
    analysis_result: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Full structured analysis output (schema-versioned)",
    )
    potential_needs: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="AI-inferred potential user needs",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Overall analysis confidence [0.0, 1.0]",
    )
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        comment="ID of the PromptVersion used for analysis (FK added in P2)",
    )
    rule_match_source: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Rule engine match source: rule_based / hybrid / ai_only",
    )
    model_version: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="AI model version used for analysis",
    )
    latency_ms: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        comment="AI analysis latency in milliseconds",
    )

    # --- Relationships ---

    session: Mapped["EmotionSession"] = relationship(
        "EmotionSession",
        back_populates="emotion_analysis",
        lazy="select",
    )

    def __repr__(self) -> str:
        return (
            f"<EmotionAnalysis id={self.id} "
            f"primary={self.primary_emotion!r} "
            f"intensity={self.intensity}>"
        )
