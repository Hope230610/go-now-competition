"""Mixin providing soft delete via deleted_at column."""

from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column


class SoftDeleteMixin:
    """Provides deleted_at column for soft-delete support.

    Used only on entities that permit soft deletion:
    User, ScenarioRule, PromptTemplate, PersonalizationProfile.

    Query filtering: always add WHERE deleted_at IS NULL.
    Use SQLAlchemy event listeners or Repository methods to enforce.

    Note: the partial index idx_{table}_active (WHERE deleted_at IS NULL)
    must be declared in each model's __table_args__ explicitly.
    """

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Soft delete timestamp; NULL means active",
    )
