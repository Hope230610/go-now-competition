"""SafetyState — cross-session crisis protection state per device.

Tracks crisis events and determines safety elevation level.
One row per device_id. Updated on each crisis detection.
Read at pipeline start to gate recommendations and memory writes.
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, TimestampMixin


class SafetyState(Base, IDMixin, TimestampMixin):
    """Cross-session safety state for a device.

    Persists crisis history so that subsequent sessions
    receive elevated protection when the user has expressed
    crisis-level distress in recent sessions.
    """

    __tablename__ = "safety_states"

    __table_args__ = (
        {"comment": "Cross-session crisis protection state per device"},
    )

    device_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
        index=True,
        comment="Device identifier (X-Device-ID header)",
    )

    # Crisis tracking
    safety_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="none",
        comment="Protection level: none | elevated | locked",
    )
    crisis_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Total crisis events recorded for this device",
    )
    crisis_count_24h: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
        comment="Crisis events in last 24 hours (reset on decay)",
    )

    # Timestamps
    last_crisis_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of most recent crisis event",
    )
    elevated_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When elevated protection expires (null = no expiry set)",
    )
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When LOCKED state was entered",
    )

    def __repr__(self) -> str:
        return (
            f"<SafetyState device={self.device_id} "
            f"level={self.safety_level} crises={self.crisis_count}>"
        )
