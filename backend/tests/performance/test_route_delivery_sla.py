"""SLA proof for route competition delivery."""

from __future__ import annotations

import pytest

from scripts.benchmark_route_delivery import run_benchmark


@pytest.mark.asyncio
async def test_route_delivery_local_fallback_p95_under_10s() -> None:
    metrics = await run_benchmark(runs_per_scenario=1)

    assert metrics["runs"] == 5
    assert metrics["success_rate"] == 1.0
    assert metrics["p95_ms"] < 10000
    assert metrics["p99_ms"] < 10000
    assert metrics["failures"] == []
