"""Governance enforcement metrics and observability.

Tracks enforcement gate load times, capability block counts,
promotion success, rollback counts, and shadow adaptation metrics.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class GovernanceMetrics:
    """Aggregated governance enforcement metrics for observability."""

    # Gate metrics
    enforcement_gate_load_ms: float = 0.0
    enforcement_fallback_count: int = 0
    enforcement_default_count: int = 0

    # Capability block counts
    capability_block_le: int = 0
    capability_block_write_policy: int = 0
    capability_block_personalize: int = 0
    capability_block_experiment: int = 0
    capability_block_memory_mutation: int = 0

    # Shadow adaptation metrics
    shadow_proposed_count: int = 0
    shadow_promoted_count: int = 0
    shadow_blocked_count: int = 0
    shadow_rollback_count: int = 0

    def record_gate_load(self, load_ms: float, source: str) -> None:
        """Record gate load time and source."""
        self.enforcement_gate_load_ms = load_ms
        if source == "fail_closed":
            self.enforcement_fallback_count += 1
        elif source == "default":
            self.enforcement_default_count += 1

    def record_capability_block(self, capability: str) -> None:
        """Record a capability block event."""
        block_map = {
            "LEARN": "capability_block_le",
            "WRITE_POLICY": "capability_block_write_policy",
            "PERSONALIZE": "capability_block_personalize",
            "EXPERIMENT": "capability_block_experiment",
            "MEMORY_MUTATION": "capability_block_memory_mutation",
        }
        attr = block_map.get(capability)
        if attr:
            setattr(self, attr, getattr(self, attr) + 1)

    def record_shadow_event(self, event_type: str) -> None:
        """Record a shadow adaptation event."""
        event_map = {
            "proposed": "shadow_proposed_count",
            "promoted": "shadow_promoted_count",
            "blocked": "shadow_blocked_count",
            "rollback": "shadow_rollback_count",
        }
        attr = event_map.get(event_type)
        if attr:
            setattr(self, attr, getattr(self, attr) + 1)

    def to_dict(self) -> dict:
        """Serialize metrics for logging."""
        return {
            "gate_load_ms": round(self.enforcement_gate_load_ms, 2),
            "fallback_count": self.enforcement_fallback_count,
            "default_count": self.enforcement_default_count,
            "blocks": {
                "LEARN": self.capability_block_le,
                "WRITE_POLICY": self.capability_block_write_policy,
                "PERSONALIZE": self.capability_block_personalize,
                "EXPERIMENT": self.capability_block_experiment,
                "MEMORY_MUTATION": self.capability_block_memory_mutation,
            },
            "shadow": {
                "proposed": self.shadow_proposed_count,
                "promoted": self.shadow_promoted_count,
                "blocked": self.shadow_blocked_count,
                "rollback": self.shadow_rollback_count,
            },
        }


# Global metrics instance (per-process, not per-request)
_governance_metrics = GovernanceMetrics()


def get_governance_metrics() -> GovernanceMetrics:
    """Get the global governance metrics instance."""
    return _governance_metrics
