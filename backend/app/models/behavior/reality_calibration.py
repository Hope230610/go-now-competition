"""BehavioralCalibrationRecord — weekly comfort vs activation calibration.

Tracks comfort-score vs activation-score divergence to detect when the system
is becoming a comfort loop rather than a behavioral activation system.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins.id_mixin import IDMixin
from app.models.mixins.timestamp_mixin import TimestampMixin


class BehavioralCalibrationRecord(Base, IDMixin, TimestampMixin):
    """Weekly behavioral calibration snapshot.

    Computes comfort_score (engagement-based) and activation_score
    (behavioral outcome-based) per user per week. Detects divergence
    when comfort rises but activation falls over 3+ consecutive weeks.
    """

    __tablename__ = "behavioral_calibration_records"

    __table_args__ = (
        UniqueConstraint("user_id", "week_start", name="uq_behavioral_cal_user_week"),
        Index("idx_behavioral_cal_user", "user_id", "week_start"),
        {"comment": "Weekly behavioral calibration records per user"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to users",
    )
    week_start: Mapped[datetime | None] = mapped_column(
        Date,
        nullable=False,
        comment="Start date of the weekly calibration window",
    )
    comfort_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Engagement-based comfort metric (0.0-1.0)",
    )
    activation_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.0",
        comment="Behavioral activation metric (0.0-1.0)",
    )
    divergence_detected: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="false",
        comment="True when comfort↑ + activation↓ for 3+ consecutive weeks",
    )
    calibration_window: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Number of completed sessions used in calibration",
    )
    metadata_: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Flexible calibration metadata",
    )

    def __repr__(self) -> str:
        return (
            f"<BehavioralCalibrationRecord user={self.user_id} "
            f"week={self.week_start} comfort={self.comfort_score:.2f} "
            f"activation={self.activation_score:.2f} divergence={self.divergence_detected}>"
        )