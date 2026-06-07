"""ShadowPolicyLogEntry — append-only record of blocked adaptations.

Records what the system wanted to learn but was prevented from learning
by governance capability restrictions. Immutable: entries are never
modified or deleted.

Governance: visibility into what adaptations were blocked and why.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ImmutableRecordMixin


class ShadowPolicyLogEntry(Base, ImmutableRecordMixin):
    """Single shadow adaptation log entry.

    One row per blocked adaptation attempt. Append-only.
    """

    __tablename__ = "shadow_policy_log"

    __table_args__ = (
        Index("idx_spl_user_id", "user_id"),
        Index("idx_spl_signal_key", "signal_key"),
        Index("idx_spl_timestamp", "timestamp"),
        {"comment": "Append-only shadow adaptation log — P3-C"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    signal_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Preference signal key that was blocked",
    )
    proposed_value: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Value the system wanted to write",
    )
    proposed_confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Confidence of the proposed value",
    )
    blocked_by: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Capability that prevented promotion",
    )
    risk_snapshot: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="RiskProfile at time of blocked write",
    )
    runtime_state: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="RuntimeState at time of blocked write",
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<ShadowPolicyLog user_id={self.user_id} "
            f"signal={self.signal_key} "
            f"blocked_by={self.blocked_by}>"
        )
