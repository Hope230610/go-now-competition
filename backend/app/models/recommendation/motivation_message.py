"""MotivationMessage entity — AI 生成的行为推动语 (immutable)."""

from sqlalchemy import BigInteger, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class MotivationMessage(Base, IDMixin, ImmutableMixin):
    """MotivationMessage — the final push to get the user moving.

    This is the last touchpoint in the recommendation chain:
    a carefully crafted message that encourages action without pressure.

    Tone requirements: 温和 · 克制 · 有陪伴感 · 不油腻 · 不说教

    Immutable: generated once by LLM, stored as-is.
    """

    __tablename__ = "motivation_messages"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_motivation_messages_public_id"),
        Index("idx_motivation_messages_recommendation", "recommendation_id"),
        {"comment": "Immutable AI-generated motivation message per recommendation"},
    )

    recommendation_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("recommendations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        comment="Parent recommendation ID (1:1 with recommendation)",
    )
    message_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="The generated motivation message content",
    )
    style: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Message style: gentle / data_driven / activity_suggestion / companion",
    )
    prompt_version_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        comment="PromptVersion used to generate this message (FK added in P2)",
    )
    latency_ms: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        comment="LLM generation latency in milliseconds",
    )

    # --- Relationships ---

    recommendation: Mapped["Recommendation"] = relationship(
        "Recommendation",
        back_populates="motivation_message",
        lazy="select",
    )

    def __repr__(self) -> str:
        preview = self.message_text[:30] if self.message_text else ""
        return f"<MotivationMessage id={self.id} style={self.style!r} text={preview!r}>"
