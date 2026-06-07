"""ExposureRecord — captures the actual intervention delivered to a user during a session."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class ExposureRecord(Base, IDMixin, ImmutableMixin):
    """Immutable record of what was ACTUALLY delivered to the user during pipeline execution.

    Created BEFORE recommendation generation. Captures the final intervention parameters
    after all overrides, safety adjustments, and governance gates. Persists even if the
    pipeline fails afterward.

    The behavioral_state_snapshot freezes the user's behavioral state at exposure time
    for retrospective stratification.
    """

    __tablename__ = "exposure_records"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_exposure_records_public_id"),
        Index("idx_exposure_records_session", "session_id"),
        Index("idx_exposure_records_experiment", "experiment_definition_id"),
        Index("idx_exposure_records_user", "user_id"),
        {"comment": "Exposure records — what intervention was actually delivered per session"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to the emotion session",
    )
    experiment_definition_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to experiment definition",
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="User ID for querying",
    )
    variant_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Assigned variant name",
    )
    applied_parameters: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Final InterventionProfile parameters after all overrides",
    )
    behavioral_state_snapshot: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Frozen behavioral state at exposure time",
    )
    policy_applied: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Policy name that was applied (e.g. empathy_only, neutral_suggestion)",
    )
    pipeline_outcome: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="success",
        comment="Pipeline outcome: success/failed",
    )

    def __repr__(self) -> str:
        return (
            f"<ExposureRecord id={self.id} "
            f"session={self.session_id} "
            f"variant={self.variant_name!r} "
            f"outcome={self.pipeline_outcome!r}>"
        )
