"""RuntimeCapabilityState — persisted capability permissions per-user.

Stores the current capability permissions, runtime state, and shadow
adaptation data for each user. Used by the governance enforcement gate
to determine what adaptive features are allowed at pipeline time.

Governance: single source of truth for pipeline-time capability enforcement.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RuntimeCapabilityState(Base):
    """Persisted runtime capability state for a single user.

    One row per user. Updated by the governance pipeline after each evaluation.
    Read by the enforcement gate at pipeline start.
    """

    __tablename__ = "runtime_capability_state"

    __table_args__ = (
        {"comment": "Persisted runtime capability state per-user — P3-C enforcement"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    capabilities: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="CapabilityPermissions as JSONB: {le, write_policy, personalize, experiment, memory_mutation}",
    )
    runtime_state: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="ACTIVE",
        comment="RuntimeState: ACTIVE | DEGRADED | SHADOW | FREEZE | RECOVERING | REVALIDATING",
    )
    risk_snapshot: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="RiskProfile at time of last governance evaluation",
    )
    proposed_runtime: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Proposed adaptations not yet promoted to active",
    )
    active_runtime: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Currently active adaptations (scoring weights, policy params)",
    )
    last_active_snapshot: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Snapshot of active_runtime before FREEZE for rollback/recovery",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Capabilities expire after this timestamp (default: updated_at + 24h)",
    )
    recovery_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when RECOVERING state began (for ramp-up timing)",
    )
    last_governance_evaluation_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of last governance pipeline evaluation",
    )

    def __repr__(self) -> str:
        return (
            f"<RuntimeCapabilityState user_id={self.user_id} "
            f"state={self.runtime_state} "
            f"updated={self.updated_at}>"
        )
