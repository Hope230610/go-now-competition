"""PromptDriftSnapshot — records prompt hash for drift detection.

Captures the SHA-256 hash of the compiled prompt and input for each session,
enabling detection of prompt drift (same input → different prompt).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class PromptDriftSnapshot(Base, IDMixin, TimestampMixin):
    """Per-session prompt drift snapshot.

    One row per pipeline execution. Records hashes for drift comparison.
    """

    __tablename__ = "prompt_drift_snapshots"

    __table_args__ = (
        Index("idx_pds_user_session", "user_id", "session_id"),
        Index("idx_pds_recorded_at", "recorded_at"),
        {"comment": "Prompt drift detection snapshots — P3.1 context budget"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="FK to emotion_sessions",
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="FK to users",
    )
    prompt_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hash of the compiled motivation prompt",
    )
    input_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 hash of (user_input + behavioral_context)",
    )
    is_drift: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="True if drift detected (same input, different prompt)",
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="When this snapshot was recorded",
    )

    def __repr__(self) -> str:
        return (
            f"<PromptDrift session_id={self.session_id} "
            f"is_drift={self.is_drift}>"
        )
