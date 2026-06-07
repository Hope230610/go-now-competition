"""CirculationJob — the unit of work for behavioral circulation.

Each job represents a single circulation run through the orchestrator's
stage pipeline. Job IDs are deterministic for deduplication.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum, StrEnum


class CirculationStage(StrEnum):
    """Ordered stages in the behavioral circulation pipeline."""

    INTAKE = "intake"
    INTERPRETATION = "interpretation"
    SIGNAL_EXTRACTION = "signal_extraction"
    LONGITUDINAL_UPDATE = "longitudinal_update"
    RECOVERY_UPDATE = "recovery_update"
    TEMPORAL_UPDATE = "temporal_update"
    OUTCOME_EVALUATION = "outcome_evaluation"
    DELAYED_OUTCOME_EVALUATION = "delayed_outcome_evaluation"
    GOVERNANCE_REWARD = "governance_reward"
    REALITY_ALIGNMENT = "reality_alignment"
    GOVERNANCE_VALIDATION = "governance_validation"
    ADAPTIVE_REFRESH = "adaptive_refresh"
    OBSERVABILITY = "observability"


# All stages in mandatory execution order
STAGE_ORDER: list[CirculationStage] = list(CirculationStage)

# Governance validation must precede adaptive refresh — this is a hard invariant
GOVERNANCE_GATE = CirculationStage.GOVERNANCE_VALIDATION
REFRESH_STAGE = CirculationStage.ADAPTIVE_REFRESH


class JobPriority(IntEnum):
    """Job priority levels — lower is higher priority."""

    CRITICAL = 0
    NORMAL = 1
    DEFERRED = 2


class StageOutcome(StrEnum):
    """Outcome of a single stage execution."""

    SUCCESS = "success"
    DEGRADED = "degraded"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class CirculationJob:
    """A behavioral circulation unit of work.

    Job IDs are deterministic: same (user_id, stage, trigger) always
    produces the same job_id, enabling idempotent deduplication.
    """

    user_id: int
    trigger_event_id: int | None = None
    session_id: int | None = None
    priority: JobPriority = JobPriority.NORMAL
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    attempts: int = 0
    max_attempts: int = 3
    job_id: str = ""
    stages_completed: list[str] = field(default_factory=list)
    stages_degraded: list[str] = field(default_factory=list)
    stages_failed: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.job_id:
            self.job_id = self._generate_job_id()

    def _generate_job_id(self) -> str:
        trigger = str(self.trigger_event_id or "session")
        raw = f"{self.user_id}:{trigger}:{int(self.created_at.timestamp())}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    @property
    def is_terminal(self) -> bool:
        return self.attempts >= self.max_attempts or bool(self.stages_failed)

    def mark_stage(self, stage: CirculationStage, outcome: StageOutcome) -> None:
        stage_name = stage.value
        if outcome == StageOutcome.SUCCESS:
            self.stages_completed.append(stage_name)
        elif outcome == StageOutcome.DEGRADED:
            self.stages_degraded.append(stage_name)
        elif outcome == StageOutcome.FAILED:
            self.stages_failed.append(stage_name)
