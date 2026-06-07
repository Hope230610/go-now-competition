"""GovernanceAuditLogger — append-only governance event log.

Creates typed audit entries for all governance decisions.
Delegates persistence to GovernanceRepository.

Pattern: thin wrapper that validates event types and
produces GovernanceAuditEntry objects. Caller batch-writes.
"""

from __future__ import annotations

from datetime import datetime, timezone

import structlog

from app.schemas.governance import (
    EVENT_TYPE_TAXONOMY,
    GovernanceAuditEntry,
)

logger = structlog.get_logger(__name__)


class GovernanceAuditLogger:
    """Creates governance audit entries with event type validation.

    Pure entry creation — does NOT write to DB.
    The governance_pipeline orchestrator collects entries
    and batch-writes via GovernanceRepository.
    """

    def log_event(
        self,
        user_id: int,
        event_type: str,
        event_payload: dict,
        risk_snapshot: dict | None = None,
        decision_trace: dict | None = None,
    ) -> GovernanceAuditEntry:
        """Create a typed audit entry.

        Args:
            user_id: User ID.
            event_type: One of EVENT_TYPE_TAXONOMY.
            event_payload: Full event data.
            risk_snapshot: Optional RiskProfile dict.
            decision_trace: Optional decision pathway.

        Returns:
            GovernanceAuditEntry ready for batch persistence.

        Raises:
            ValueError: If event_type not in taxonomy.
        """
        if event_type not in EVENT_TYPE_TAXONOMY:
            raise ValueError(
                f"Unknown event_type '{event_type}'. "
                f"Must be one of: {sorted(EVENT_TYPE_TAXONOMY)}"
            )

        entry = GovernanceAuditEntry(
            user_id=user_id,
            event_type=event_type,
            event_payload=event_payload,
            risk_snapshot=risk_snapshot,
            decision_trace=decision_trace,
            timestamp=datetime.now(timezone.utc),
        )

        logger.info(
            "governance_audit_entry_created",
            user_id=user_id,
            event_type=event_type,
        )

        return entry
