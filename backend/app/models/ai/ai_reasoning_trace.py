"""AIReasoningTrace entity — AI 推理链路完整记录 (immutable, append-only)."""

from sqlalchemy import BigInteger, ForeignKey, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin, TraceMixin


class AIReasoningTrace(Base, IDMixin, ImmutableMixin, TraceMixin):
    """AIReasoningTrace — complete record of one AI reasoning step.

    Records everything needed to reproduce a recommendation:
    - Which PromptVersion was used
    - Complete input snapshot (emotion analysis + scenario + candidates)
    - Complete output snapshot (raw LLM response + parsed results)
    - Performance metrics (latency, token usage)

    Append-only: never modified or deleted. This is the audit backbone
    for AI recommendation quality and debugging.

    Partitioned by created_at (monthly) in production.
    """

    __tablename__ = "ai_reasoning_traces"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_ai_reasoning_traces_public_id"),
        Index("idx_ai_reasoning_traces_session", "session_id"),
        Index("idx_ai_reasoning_traces_prompt_version", "prompt_version_id"),
        Index("idx_ai_reasoning_traces_trace_id", "trace_id"),
        Index("idx_ai_reasoning_traces_created", text("created_at DESC")),
        {"comment": "Immutable append-only AI reasoning trace for full auditability"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="Parent session ID",
    )
    span_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        comment="Sub-step identifier within the reasoning chain",
    )
    step_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Reasoning step type: emotion_analysis / scenario_reasoning / recommendation_generation / motivation_generation",
    )
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        comment="PromptVersion used (FK added in P2)",
    )
    input_payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Complete input snapshot for exact reproducibility",
    )
    output_payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Complete output snapshot (raw LLM response + parsed results)",
    )
    model_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="AI model identifier (e.g. gemini-2.0-flash)",
    )
    model_version: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Model version string",
    )
    latency_ms: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Total latency for this reasoning step in milliseconds",
    )
    token_usage_prompt: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Prompt tokens consumed",
    )
    token_usage_completion: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Completion tokens consumed",
    )
    token_usage_total: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Total tokens consumed",
    )
    finish_reason: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="LLM finish reason: stop / max_tokens / safety / error",
    )
    is_success: Mapped[bool] = mapped_column(
        nullable=False,
        server_default="true",
        comment="Whether this reasoning step completed successfully",
    )
    error_detail: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
        comment="Error details if step failed",
    )

    # --- Relationships ---

    session: Mapped["EmotionSession"] = relationship(
        "EmotionSession",
        back_populates="reasoning_traces",
        lazy="select",
    )

    def __repr__(self) -> str:
        return (
            f"<AIReasoningTrace id={self.id} "
            f"step={self.step_type!r} "
            f"latency={self.latency_ms}ms>"
        )
