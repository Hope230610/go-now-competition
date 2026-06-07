"""GovernanceAuditLogEntry — append-only audit trail for governance.

Tracks all longitudinal signal operations and reward governance events:
creation, usage, modification, deletion, risk scoring, reward validation,
adaptive pause. Append-only: entries are never modified or deleted.

Governance: mandatory audit trail for all governance decisions.
Cannot be modified or deleted — append-only enforcement.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ImmutableRecordMixin


class GovernanceAuditLogEntry(Base, ImmutableRecordMixin):
    """Single governance audit log entry.

    One row per audited operation. Append-only.
    """

    __tablename__ = "governance_audit_log"

    __table_args__ = (
        Index("idx_gal_user_id", "user_id"),
        Index("idx_gal_enforcement_point", "enforcement_point"),
        Index("idx_gal_timestamp", "timestamp"),
        Index("idx_gal_event_type", "event_type"),
        {"comment": "Governance audit log — append-only — P3-C"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )
    signal_key: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Signal key or event type involved in the audited operation",
    )
    creation_rationale: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Why this signal was created or modified",
    )
    usage_context: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="How this signal was used in scoring/intervention",
    )
    enforcement_point: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Where governance was enforced: creation | scoring | deletion | validation | governance",
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    # P3-C extension: reward-level governance events
    event_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Governance event type: risk_scored | reward_computed | reward_accepted | reward_rejected | reward_ignored | adaptive_learning_paused | adaptive_learning_resumed | adaptive_layer_bypassed",
    )
    event_payload: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Full event data payload",
    )
    risk_snapshot: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="RiskProfile at time of event",
    )
    decision_trace: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Decision pathway trace for forensic analysis",
    )

    def __repr__(self) -> str:
        return (
            f"<GovernanceAuditLog user_id={self.user_id} "
            f"key={self.signal_key} "
            f"point={self.enforcement_point} "
            f"event={self.event_type}>"
        )
