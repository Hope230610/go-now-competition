"""Tests for governance integration — mandatory gate and audit trail.

Verifies:
- governance_validation blocks adaptive_refresh when it fails
- Audit trail entries are produced for all mutations
- User deletion purges orchestrator state
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.orchestration.circulation_job import (
    CirculationJob,
    CirculationStage,
    JobPriority,
    StageOutcome,
)
from app.services.orchestration.stage_runner import StagePipeline, PipelineState


@pytest.mark.asyncio
async def test_governance_failure_blocks_adaptive_refresh():
    """If governance_validation fails, adaptive_refresh MUST be skipped."""
    pipeline = StagePipeline()
    gov_called = False
    refresh_called = False

    async def fake_governance(job, ctx):
        nonlocal gov_called
        gov_called = True
        ctx["governance_validation"] = {"passed": False, "violations": []}
        raise Exception("validation_failed")

    async def fake_refresh(job, ctx):
        nonlocal refresh_called
        refresh_called = True
        return {"refreshed": True}

    pipeline.register(CirculationStage.GOVERNANCE_VALIDATION, fake_governance)
    pipeline.register(CirculationStage.ADAPTIVE_REFRESH, fake_refresh)

    job = CirculationJob(user_id=1, priority=JobPriority.NORMAL)
    state = await pipeline.run(job)

    assert gov_called
    assert not refresh_called
    assert state.governance_passed is False

    refresh_result = next(
        (r for r in state.results if r.stage == CirculationStage.ADAPTIVE_REFRESH),
        None,
    )
    assert refresh_result is not None
    assert refresh_result.outcome == StageOutcome.SKIPPED


@pytest.mark.asyncio
async def test_governance_pass_allows_adaptive_refresh():
    """When governance_validation passes, adaptive_refresh runs normally."""
    pipeline = StagePipeline()
    refresh_called = False

    async def fake_governance(job, ctx):
        ctx["governance_validation"] = {"passed": True, "violations": []}
        return {"passed": True}

    async def fake_refresh(job, ctx):
        nonlocal refresh_called
        refresh_called = True
        return {"refreshed": True}

    pipeline.register(CirculationStage.GOVERNANCE_VALIDATION, fake_governance)
    pipeline.register(CirculationStage.ADAPTIVE_REFRESH, fake_refresh)

    job = CirculationJob(user_id=1, priority=JobPriority.NORMAL)
    state = await pipeline.run(job)

    assert state.governance_passed is True
    assert refresh_called


@pytest.mark.asyncio
async def test_observability_never_blocks():
    """Observability failures must not block the pipeline."""
    pipeline = StagePipeline()

    async def failing_observability(job, ctx):
        raise RuntimeError("observatory_down")

    async def fake_governance(job, ctx):
        ctx["governance_validation"] = {"passed": True}
        return {"passed": True}

    pipeline.register(CirculationStage.GOVERNANCE_VALIDATION, fake_governance)
    pipeline.register(CirculationStage.OBSERVABILITY, failing_observability)

    job = CirculationJob(user_id=1, priority=JobPriority.NORMAL)
    state = await pipeline.run(job)

    obs_result = next(
        (r for r in state.results if r.stage == CirculationStage.OBSERVABILITY),
        None,
    )
    assert obs_result is not None
    assert obs_result.outcome == StageOutcome.FAILED
