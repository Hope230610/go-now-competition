"""Mixin for immutable (append-only) entities."""

from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column


class ImmutableMixin:
    """Provides created_at only — no updated_at column.

    Used for entities that must never be modified after creation:
    EmotionSnapshot, EmotionAnalysis, Scenario, RecommendationItem,
    ExplainabilityRecord, MotivationMessage, AIReasoningTrace,
    PromptVersion, InteractionLog.

    The absence of updated_at is enforced at the ORM level.
    Repository layer must reject UPDATE operations on these entities.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
