"""BehaviorRuntimeOrchestrator — central behavioral circulation kernel.

Owns the stage pipeline, manages CirculationJobs, dispatches on event/session
triggers, and exposes pre-pipeline context loading for Tier 1 sync access.

Governance: single coordination point — all governance enforcement is centralized here.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import structlog

from app.db.session import AsyncSessionLocal
from app.services.orchestration.circulation_job import (
    CirculationJob,
    CirculationStage,
    JobPriority,
    STAGE_ORDER,
)
from app.services.orchestration.job_queue import CirculationJobQueue
from app.services.orchestration.stage_runner import StagePipeline
from app.services.orchestration.pre_pipeline import PrePipelineLoader, BehavioralContext
from app.services.orchestration.stages import (
    intake_stage,
    interpretation_stage,
    signal_extraction_stage,
    longitudinal_update_stage,
    recovery_update_stage,
    temporal_update_stage,
    outcome_evaluation_stage,
    delayed_outcome_evaluation_stage,
    reality_alignment_stage,
    governance_validation_stage,
    adaptive_refresh_stage,
    observability_stage,
)

logger = structlog.get_logger(__name__)


class BehaviorRuntimeOrchestrator:
    """Central behavioral circulation kernel.

    Two-tier execution:
    - Tier 1 (sync): load_pre_pipeline_context() — <50ms, read-only
    - Tier 2 (async): dispatch_circulation() — background processing

    Lifecycle:
    1. Event received → dispatch CirculationJob
    2. Job processed through stage pipeline
    3. State updated with bounded adaptive refresh
    4. Observability emitted
    """

    def __init__(self) -> None:
        self._queue = CirculationJobQueue()
        self._pipeline = self._build_pipeline()
        self._loader = PrePipelineLoader()
        self._running_tasks: dict[str, asyncio.Task] = {}

    def _build_pipeline(self) -> StagePipeline:
        pipeline = StagePipeline()
        pipeline.register(CirculationStage.INTAKE, intake_stage)
        pipeline.register(CirculationStage.INTERPRETATION, interpretation_stage)
        pipeline.register(CirculationStage.SIGNAL_EXTRACTION, signal_extraction_stage)
        pipeline.register(CirculationStage.LONGITUDINAL_UPDATE, longitudinal_update_stage)
        pipeline.register(CirculationStage.RECOVERY_UPDATE, recovery_update_stage)
        pipeline.register(CirculationStage.TEMPORAL_UPDATE, temporal_update_stage)
        pipeline.register(CirculationStage.OUTCOME_EVALUATION, outcome_evaluation_stage)
        pipeline.register(CirculationStage.DELAYED_OUTCOME_EVALUATION, delayed_outcome_evaluation_stage)
        from app.services.orchestration.stages.governance_reward import governance_reward_stage
        pipeline.register(CirculationStage.GOVERNANCE_REWARD, governance_reward_stage)
        pipeline.register(CirculationStage.REALITY_ALIGNMENT, reality_alignment_stage)
        pipeline.register(CirculationStage.GOVERNANCE_VALIDATION, governance_validation_stage)
        pipeline.register(CirculationStage.ADAPTIVE_REFRESH, adaptive_refresh_stage)
        pipeline.register(CirculationStage.OBSERVABILITY, observability_stage)
        return pipeline

    # -- Tier 1: Synchronous pre-pipeline context loading ----------------------

    async def load_pre_pipeline_context(
        self,
        db,
        user_id: int,
        session_id: int,
    ) -> BehavioralContext:
        """Load behavioral context synchronously before pipeline execution.

        Latency budget: <50ms (DB reads only, no computation).
        """
        return await self._loader.load(db, user_id, session_id)

    # -- Tier 2: Asynchronous post-event circulation ---------------------------

    async def dispatch_event_circulation(
        self,
        db,
        user_id: int,
        session_id: int | None = None,
        events: list | None = None,
        priority: JobPriority = JobPriority.NORMAL,
    ) -> CirculationJob | None:
        """Dispatch a CirculationJob for post-event circulation.

        Returns the job if enqueued, None if deduplicated or at cap.
        """
        trigger_event_id = None
        if events and hasattr(events[0], "id"):
            trigger_event_id = events[0].id

        job = CirculationJob(
            user_id=user_id,
            trigger_event_id=trigger_event_id,
            session_id=session_id,
            priority=priority,
        )

        enqueued = await self._queue.submit(job)
        if not enqueued:
            return None

        task = asyncio.create_task(
            self._process_job(job, events or []),
            name=f"circulation:{job.job_id[:8]}",
        )
        self._running_tasks[job.job_id] = task
        task.add_done_callback(lambda t: self._running_tasks.pop(job.job_id, None))

        return job

    async def dispatch_session_circulation(
        self,
        db,
        user_id: int,
        session_id: int,
        events: list | None = None,
    ) -> CirculationJob | None:
        """Dispatch circulation on session close."""
        return await self.dispatch_event_circulation(
            db=db,
            user_id=user_id,
            session_id=session_id,
            events=events,
            priority=JobPriority.NORMAL,
        )

    async def _process_job(
        self,
        job: CirculationJob,
        events: list,
    ) -> None:
        """Process a single circulation job through the stage pipeline.

        Creates an independent DB session so the background task does not
        share the request-level session (avoids flush-reentrancy conflicts).
        """
        started = time.monotonic()
        try:
            async with AsyncSessionLocal() as db:
                initial_context: dict[str, Any] = {
                    "raw_events": events,
                    "user_id": job.user_id,
                    "session_id": job.session_id,
                    "db": db,
                }

                state = await self._pipeline.run(job, initial_context)
                await db.commit()

            latency_ms = (time.monotonic() - started) * 1000
            logger.info(
                "circulation.job_complete",
                job_id=job.job_id[:8],
                user_id=job.user_id,
                latency_ms=round(latency_ms, 1),
                stages_completed=len([r for r in state.results if r.outcome.value == "success"]),
                governance_passed=state.governance_passed,
            )
        except Exception as exc:
            logger.error(
                "circulation.job_failed",
                job_id=job.job_id[:8],
                user_id=job.user_id,
                error=str(exc),
            )
        finally:
            self._queue.complete(job)

    # -- Observability ---------------------------------------------------------

    @property
    def queue_depth(self) -> int:
        return self._queue.pending_count

    @property
    def in_flight_count(self) -> int:
        return self._queue.in_flight_count

    def purge_user(self, user_id: int) -> int:
        """Remove all jobs for a user (deletion compliance)."""
        return self._queue.purge_user(user_id)
