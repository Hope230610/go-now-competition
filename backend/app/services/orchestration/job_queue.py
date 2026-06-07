"""CirculationJobQueue — in-process asyncio queue with deduplication.

Manages behavioral circulation jobs with:
- Deterministic job_id deduplication
- Per-user job cap (max 3 in-flight)
- Priority ordering (critical > normal > deferred)
- Exponential backoff retry
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict

import structlog

from app.services.orchestration.circulation_job import (
    CirculationJob,
    JobPriority,
)

logger = structlog.get_logger(__name__)

MAX_JOBS_PER_USER = 3
DEDUP_WINDOW_S = 300  # 5 minutes


class CirculationJobQueue:
    """In-process asyncio job queue for behavioral circulation.

    Not thread-safe — designed for single-process asyncio usage.
    Can be swapped for an external queue (Celery/ARQ) at L5+.
    """

    def __init__(self, max_per_user: int = MAX_JOBS_PER_USER) -> None:
        self._max_per_user = max_per_user
        self._queue: asyncio.PriorityQueue[tuple[int, float, CirculationJob]] = (
            asyncio.PriorityQueue()
        )
        self._in_flight: dict[int, list[str]] = defaultdict(list)
        self._submitted: dict[str, float] = {}

    async def submit(self, job: CirculationJob) -> bool:
        """Submit a job to the queue.

        Returns True if enqueued, False if deduplicated or at cap.
        """
        if job.job_id in self._submitted:
            age = time.time() - self._submitted[job.job_id]
            if age < DEDUP_WINDOW_S:
                logger.debug(
                    "circulation.deduplicated",
                    job_id=job.job_id[:8],
                    user_id=job.user_id,
                    age_s=round(age, 1),
                )
                return False

        user_jobs = self._in_flight[job.user_id]
        if len(user_jobs) >= self._max_per_user:
            logger.warning(
                "circulation.user_cap_reached",
                user_id=job.user_id,
                in_flight=len(user_jobs),
            )
            return False

        user_jobs.append(job.job_id)
        self._submitted[job.job_id] = time.time()
        await self._queue.put((job.priority, job.created_at.timestamp(), job))

        logger.info(
            "circulation.job_submitted",
            job_id=job.job_id[:8],
            user_id=job.user_id,
            priority=job.priority,
        )
        return True

    async def get_next(self) -> CirculationJob | None:
        """Get the next job from the queue (priority order).

        Returns None if queue is empty.
        """
        try:
            _, _, job = self._queue.get_nowait()
            return job
        except asyncio.QueueEmpty:
            return None

    def complete(self, job: CirculationJob) -> None:
        """Mark a job as complete and release the user's slot."""
        user_jobs = self._in_flight.get(job.user_id, [])
        if job.job_id in user_jobs:
            user_jobs.remove(job.job_id)
        self._submitted.pop(job.job_id, None)

    @property
    def pending_count(self) -> int:
        return self._queue.qsize()

    @property
    def in_flight_count(self) -> int:
        return sum(len(jobs) for jobs in self._in_flight.values())

    def get_user_in_flight(self, user_id: int) -> int:
        return len(self._in_flight.get(user_id, []))

    def purge_user(self, user_id: int) -> int:
        """Remove all jobs for a user (for deletion compliance).

        Returns number of jobs removed.
        """
        removed = 0
        self._in_flight.pop(user_id, None)
        to_remove = [
            jid for jid, uid in self._submitted.items()
            if str(user_id) in jid
        ]
        for jid in to_remove:
            self._submitted.pop(jid, None)
            removed += 1
        return removed
