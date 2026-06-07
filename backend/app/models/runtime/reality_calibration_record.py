"""RealityCalibrationRecord — reality alignment audit trail.

Tracks weekly comparisons of predicted vs actual user behavior.
Append-only: records are never modified or deleted.
Used to detect self-reinforcing learning loops.

Governance: calibration is per-user, append-only. Prevents
the system from validating against its own predictions.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RealityCalibrationRecord(Base):
    """Per-user weekly reality calibration record.

    One row per calibration cycle per user.
    Created by reality_alignment service weekly.
    Append-only: never modified or deleted.
    """

    __tablename__ = "reality_calibration_records"

    __table_args__ = (
        Index("idx_rcr_user_id", "user_id"),
        Index("idx_rcr_calibration_time", "calibration_time"),
        {"comment": "Reality calibration records — append-only audit trail — P3.3"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    calibration_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    predicted_vs_actual: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        comment="Comparison of predicted vs actual behavior",
    )
    calibration_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Overall alignment score 0.0-1.0",
    )
    divergence_alerts: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="List of divergence alerts detected",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<RealityCalibration user_id={self.user_id} "
            f"score={self.calibration_score:.2f}>"
        )
