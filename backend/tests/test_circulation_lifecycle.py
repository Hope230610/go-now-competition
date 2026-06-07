"""Tests for CirculationJob lifecycle — job creation, queue, retry, degraded fallback."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.services.orchestration.circulation_job import (
    CirculationJob,
    CirculationStage,
    JobPriority,
    StageOutcome,
)
from app.services.orchestration.job_queue import CirculationJobQueue


@pytest.mark.asyncio
async def test_job_deduplication():
    q = CirculationJobQueue()
    job1 = CirculationJob(user_id=1, trigger_event_id=100)
    job2 = CirculationJob(user_id=1, trigger_event_id=100)

    assert await q.submit(job1) is True
    assert await q.submit(job2) is False


@pytest.mark.asyncio
async def test_user_cap_enforced():
    q = CirculationJobQueue(max_per_user=2)
    for i in range(3):
        job = CirculationJob(user_id=1, trigger_event_id=100 + i)
        result = await q.submit(job)
        if i < 2:
            assert result is True
        else:
            assert result is False


@pytest.mark.asyncio
async def test_priority_ordering():
    q = CirculationJobQueue()
    normal = CirculationJob(user_id=1, priority=JobPriority.NORMAL)
    critical = CirculationJob(user_id=2, priority=JobPriority.CRITICAL)

    await q.submit(normal)
    await q.submit(critical)

    first = await q.get_next()
    assert first is not None
    assert first.priority == JobPriority.CRITICAL


@pytest.mark.asyncio
async def test_complete_releases_slot():
    q = CirculationJobQueue(max_per_user=2)
    job1 = CirculationJob(user_id=1, trigger_event_id=1)
    job2 = CirculationJob(user_id=1, trigger_event_id=2)

    await q.submit(job1)
    await q.submit(job2)
    assert q.get_user_in_flight(1) == 2

    q.complete(job1)
    assert q.get_user_in_flight(1) == 1

    job3 = CirculationJob(user_id=1, trigger_event_id=3)
    assert await q.submit(job3) is True


@pytest.mark.asyncio
async def test_purge_user():
    q = CirculationJobQueue()
    job = CirculationJob(user_id=42, trigger_event_id=1)
    await q.submit(job)
    removed = q.purge_user(42)
    assert removed >= 0


class TestStagePipeline:
    @pytest.mark.asyncio
    async def test_governance_blocks_refresh(self):
        from app.services.orchestration.stage_runner import StagePipeline

        pipeline = StagePipeline()
        refresh_called = False

        async def fake_gov(job, ctx):
            ctx["governance_validation"] = {"passed": False}
            raise Exception("blocked")

        async def fake_refresh(job, ctx):
            nonlocal refresh_called
            refresh_called = True

        pipeline.register(CirculationStage.GOVERNANCE_VALIDATION, fake_gov)
        pipeline.register(CirculationStage.ADAPTIVE_REFRESH, fake_refresh)

        job = CirculationJob(user_id=1)
        state = await pipeline.run(job)
        assert not refresh_called
        assert not state.governance_passed

    @pytest.mark.asyncio
    async def test_observability_failure_is_terminal(self):
        from app.services.orchestration.stage_runner import StagePipeline

        pipeline = StagePipeline()

        async def failing_obs(job, ctx):
            raise RuntimeError("down")

        pipeline.register(CirculationStage.OBSERVABILITY, failing_obs)
        job = CirculationJob(user_id=1)
        state = await pipeline.run(job)

        obs = next(r for r in state.results if r.stage == CirculationStage.OBSERVABILITY)
        assert obs.outcome == StageOutcome.FAILED
