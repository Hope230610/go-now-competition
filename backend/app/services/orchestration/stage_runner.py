"""StagePipeline — ordered stage execution with retry and degraded fallback.

Executes circulation stages in defined order with:
- Per-stage retry (exponential backoff)
- Stale-input fallback on failure
- Degraded-stage marking
- Structured log emission per stage
- Trace context propagation
- Governance validation as hard gate before adaptive refresh

Governance: governance_validation stage MUST pass before adaptive_refresh
is allowed to apply mutations.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

import structlog

from app.services.orchestration.circulation_job import (
    CirculationJob,
    CirculationStage,
    StageOutcome,
    GOVERNANCE_GATE,
    REFRESH_STAGE,
)

logger = structlog.get_logger(__name__)


@dataclass
class StageResult:
    """Result of executing a single circulation stage."""

    stage: CirculationStage
    outcome: StageOutcome
    output: Any = None
    error: str | None = None
    latency_ms: float = 0.0
    retries: int = 0


@dataclass
class StageConfig:
    """Configuration for a single stage."""

    stage: CirculationStage
    max_retries: int = 2
    backoff_base_s: float = 1.0
    backoff_max_s: float = 30.0
    is_governance_gate: bool = False
    is_observability: bool = False


# Stage configs with retry and backoff settings
STAGE_CONFIGS: dict[CirculationStage, StageConfig] = {
    CirculationStage.INTAKE: StageConfig(
        stage=CirculationStage.INTAKE, max_retries=0,
    ),
    CirculationStage.INTERPRETATION: StageConfig(
        stage=CirculationStage.INTERPRETATION, max_retries=2, backoff_base_s=1.0,
    ),
    CirculationStage.SIGNAL_EXTRACTION: StageConfig(
        stage=CirculationStage.SIGNAL_EXTRACTION, max_retries=3, backoff_base_s=1.0,
    ),
    CirculationStage.LONGITUDINAL_UPDATE: StageConfig(
        stage=CirculationStage.LONGITUDINAL_UPDATE, max_retries=3, backoff_base_s=1.0,
    ),
    CirculationStage.RECOVERY_UPDATE: StageConfig(
        stage=CirculationStage.RECOVERY_UPDATE, max_retries=2, backoff_base_s=5.0,
    ),
    CirculationStage.TEMPORAL_UPDATE: StageConfig(
        stage=CirculationStage.TEMPORAL_UPDATE, max_retries=2, backoff_base_s=5.0,
    ),
    CirculationStage.OUTCOME_EVALUATION: StageConfig(
        stage=CirculationStage.OUTCOME_EVALUATION, max_retries=1, backoff_base_s=30.0,
    ),
    CirculationStage.REALITY_ALIGNMENT: StageConfig(
        stage=CirculationStage.REALITY_ALIGNMENT, max_retries=1, backoff_base_s=60.0,
    ),
    CirculationStage.GOVERNANCE_REWARD: StageConfig(
        stage=CirculationStage.GOVERNANCE_REWARD,
        max_retries=2,
        backoff_base_s=1.0,
        is_governance_gate=True,
    ),
    CirculationStage.GOVERNANCE_VALIDATION: StageConfig(
        stage=CirculationStage.GOVERNANCE_VALIDATION,
        max_retries=2,
        backoff_base_s=1.0,
        is_governance_gate=True,
    ),
    CirculationStage.ADAPTIVE_REFRESH: StageConfig(
        stage=CirculationStage.ADAPTIVE_REFRESH, max_retries=1, backoff_base_s=5.0,
    ),
    CirculationStage.OBSERVABILITY: StageConfig(
        stage=CirculationStage.OBSERVABILITY,
        max_retries=0,
        is_observability=True,
    ),
}


# Type alias for stage functions
# Input: (job, context_dict) → output or raises
StageFn = Callable[[CirculationJob, dict[str, Any]], Awaitable[Any]]


@dataclass
class PipelineState:
    """Mutable state threaded through stage execution."""

    context: dict[str, Any] = field(default_factory=dict)
    results: list[StageResult] = field(default_factory=list)
    governance_passed: bool = False
    degraded_stages: set[str] = field(default_factory=set)


class StagePipeline:
    """Executes circulation stages in defined order.

    Stages are async callables registered per CirculationStage.
    Governance validation is a hard gate: if it fails, adaptive_refresh
    is skipped entirely.
    """

    def __init__(self) -> None:
        self._stage_fns: dict[CirculationStage, StageFn] = {}

    def register(self, stage: CirculationStage, fn: StageFn) -> None:
        self._stage_fns[stage] = fn

    async def run(
        self,
        job: CirculationJob,
        initial_context: dict[str, Any] | None = None,
    ) -> PipelineState:
        """Run all registered stages in order.

        Returns PipelineState with results and accumulated context.
        """
        state = PipelineState(context=initial_context or {})
        started = time.monotonic()

        for stage in CirculationStage:
            if stage not in self._stage_fns:
                continue

            config = STAGE_CONFIGS.get(
                stage,
                StageConfig(stage=stage, max_retries=0),
            )

            # Governance gate: skip adaptive_refresh if governance failed
            if stage == REFRESH_STAGE and not state.governance_passed:
                logger.warning(
                    "stage_pipeline.refresh_blocked_by_governance",
                    job_id=job.job_id[:8],
                    user_id=job.user_id,
                )
                result = StageResult(
                    stage=stage,
                    outcome=StageOutcome.SKIPPED,
                    error="governance_validation_failed",
                )
                state.results.append(result)
                job.mark_stage(stage, StageOutcome.SKIPPED)
                continue

            result = await self._run_stage(
                job=job,
                stage=stage,
                config=config,
                state=state,
            )
            state.results.append(result)
            job.mark_stage(stage, result.outcome)

            if config.is_governance_gate:
                state.governance_passed = result.outcome == StageOutcome.SUCCESS

            if result.outcome in (StageOutcome.DEGRADED, StageOutcome.FAILED):
                state.degraded_stages.add(stage.value)

        total_ms = (time.monotonic() - started) * 1000
        logger.info(
            "stage_pipeline.complete",
            job_id=job.job_id[:8],
            user_id=job.user_id,
            completed=len([r for r in state.results if r.outcome == StageOutcome.SUCCESS]),
            degraded=len([r for r in state.results if r.outcome == StageOutcome.DEGRADED]),
            failed=len([r for r in state.results if r.outcome == StageOutcome.FAILED]),
            total_latency_ms=round(total_ms, 1),
        )
        return state

    async def _run_stage(
        self,
        job: CirculationJob,
        stage: CirculationStage,
        config: StageConfig,
        state: PipelineState,
    ) -> StageResult:
        fn = self._stage_fns[stage]
        last_error: str | None = None
        retries = 0
        started = time.monotonic()

        for attempt in range(config.max_retries + 1):
            try:
                output = await fn(job, state.context)
                latency = (time.monotonic() - started) * 1000

                logger.debug(
                    "stage.success",
                    stage=stage.value,
                    job_id=job.job_id[:8],
                    attempt=attempt,
                    latency_ms=round(latency, 1),
                )

                if stage not in state.context:
                    state.context[stage.value] = output

                return StageResult(
                    stage=stage,
                    outcome=StageOutcome.SUCCESS,
                    output=output,
                    latency_ms=latency,
                    retries=retries,
                )

            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                retries = attempt + 1

                if attempt < config.max_retries:
                    delay = min(
                        config.backoff_base_s * (2 ** attempt),
                        config.backoff_max_s,
                    )
                    logger.warning(
                        "stage.retry",
                        stage=stage.value,
                        job_id=job.job_id[:8],
                        attempt=attempt + 1,
                        max=config.max_retries,
                        delay_s=round(delay, 1),
                        error=last_error[:200],
                    )
                    await asyncio.sleep(delay)

        latency = (time.monotonic() - started) * 1000

        if config.is_observability:
            logger.error(
                "stage.observability_failed",
                stage=stage.value,
                error=last_error,
            )
            return StageResult(
                stage=stage,
                outcome=StageOutcome.FAILED,
                error=last_error,
                latency_ms=latency,
                retries=retries,
            )

        logger.warning(
            "stage.degraded",
            stage=stage.value,
            job_id=job.job_id[:8],
            retries=retries,
            error=last_error,
        )

        return StageResult(
            stage=stage,
            outcome=StageOutcome.DEGRADED,
            error=last_error,
            latency_ms=latency,
            retries=retries,
        )
