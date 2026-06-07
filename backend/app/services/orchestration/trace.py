"""OrchestrationTrace — execution trace model for circulation runs.

Captures stage-by-stage inputs, outputs, latencies, outcomes,
state transitions, and governance decisions for debugging and auditing.

Governance: traces enable governance auditing and compliance review.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class StageTraceEntry:
    """Trace data for a single stage execution."""

    stage: str
    outcome: str
    latency_ms: float = 0.0
    retries: int = 0
    input_summary: dict = field(default_factory=dict)
    output_summary: dict = field(default_factory=dict)
    error: str | None = None


@dataclass
class OrchestrationTrace:
    """Complete trace for a single circulation run.

    One trace per CirculationJob. Queryable by trace_id.
    """

    trace_id: str
    user_id: int
    session_id: int | None = None
    job_id: str = ""
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    total_latency_ms: float = 0.0

    stages: list[StageTraceEntry] = field(default_factory=list)
    state_transition: dict | None = None
    governance_decisions: list[dict] = field(default_factory=list)
    damping_active: bool = False
    damping_factor: float = 1.0
    health_score: float | None = None

    @property
    def stages_completed(self) -> list[str]:
        return [s.stage for s in self.stages if s.outcome == "success"]

    @property
    def stages_degraded(self) -> list[str]:
        return [s.stage for s in self.stages if s.outcome == "degraded"]

    @property
    def stages_failed(self) -> list[str]:
        return [s.stage for s in self.stages if s.outcome == "failed"]

    def add_stage(self, entry: StageTraceEntry) -> None:
        self.stages.append(entry)

    def finalize(self) -> None:
        self.completed_at = datetime.now(timezone.utc)
        self.total_latency_ms = (self.completed_at - self.started_at).total_seconds() * 1000

    def to_dict(self) -> dict:
        return {
            "trace_id": self.trace_id,
            "user_pseudonym": f"anon_{self.user_id % 10000:04d}",
            "session_id": self.session_id,
            "job_id": self.job_id[:8] if self.job_id else "",
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "total_latency_ms": round(self.total_latency_ms, 1),
            "stages_completed": self.stages_completed,
            "stages_degraded": self.stages_degraded,
            "stages_failed": self.stages_failed,
            "state_transition": self.state_transition,
            "governance_decisions": self.governance_decisions,
            "damping_active": self.damping_active,
            "damping_factor": self.damping_factor,
            "health_score": self.health_score,
        }
