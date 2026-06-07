"""Benchmark the competition delivery route path.

Runs the route generator with no API keys and blocked external calls. The
measured path is the delivery FastPath: rule intent, local seed fallback, local
route building/scoring, and explainability.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


SCENARIOS: list[dict[str, Any]] = [
    {
        "name": "couple_date",
        "emotion": "happy",
        "user_text": "Couple date, relaxed food and a light walk, no long queue.",
        "user_lat": 31.2304,
        "user_lng": 121.4737,
        "time_budget_minutes": 180,
        "fixture_categories": ["comfort_food", "gentle_walk", "scenic_view"],
    },
    {
        "name": "parent_child_half_day",
        "emotion": "fatigue",
        "user_text": "Parent child half day, low pressure, easy walking.",
        "user_lat": 31.2243,
        "user_lng": 121.4691,
        "time_budget_minutes": 150,
        "fixture_categories": ["quiet_recovery", "gentle_walk", "park_relax"],
    },
    {
        "name": "tourist_day",
        "emotion": "boredom",
        "user_text": "Tourist day with city walk, culture and something memorable.",
        "user_lat": 31.2397,
        "user_lng": 121.4998,
        "time_budget_minutes": 240,
        "fixture_categories": ["photo_exploration", "market_browse", "culture"],
    },
    {
        "name": "weekend_relaxation",
        "emotion": "stress",
        "user_text": "Weekend relaxation, decompress first, avoid crowd and queue.",
        "user_lat": 39.9042,
        "user_lng": 116.4074,
        "time_budget_minutes": 120,
        "fixture_categories": ["nature_walk", "quiet_recovery", "comfort_food"],
    },
    {
        "name": "city_walk",
        "emotion": "peaceful",
        "user_text": "City walk with a calm stop, a view, and a simple snack.",
        "user_lat": 30.2741,
        "user_lng": 120.1551,
        "time_budget_minutes": 160,
        "fixture_categories": ["gentle_walk", "scenic_view", "comfort_food"],
    },
]


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * percentile / 100
    lower = int(rank)
    upper = min(lower + 1, len(ordered) - 1)
    weight = rank - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _configure_no_key_mode() -> None:
    os.environ["GEMINI_API_KEY"] = ""
    os.environ["AI_API_KEY"] = ""
    os.environ["AI_API_BASE_URL"] = ""
    os.environ["AI_PROVIDER"] = "gemini"
    os.environ["AMAP_API_KEY"] = ""
    os.environ["ACTION_INTELLIGENCE_ENABLED"] = "false"

    from app.core.config import get_settings
    from app.core import poi_config

    get_settings.cache_clear()
    poi_config._poi_config = None


async def _empty_seed_candidates(*args: Any, **kwargs: Any) -> dict:
    return {}


async def _blocked_external_call(*args: Any, **kwargs: Any) -> Any:
    raise RuntimeError("external dependency disabled for delivery benchmark")


async def run_benchmark(runs_per_scenario: int = 2) -> dict[str, Any]:
    """Run the local delivery benchmark and return JSON-serializable metrics."""

    _configure_no_key_mode()

    from app.schemas.route import RoutePlanRequest
    from app.services.route_planner.recovery_route_generator import (
        RecoveryRouteGenerator,
    )

    durations: list[float] = []
    failures: list[dict[str, str]] = []
    degraded_count = 0

    with patch(
        "app.services.route_planner.candidate_retriever."
        "CandidateRetriever.retrieve_candidates",
        new=_empty_seed_candidates,
    ), patch(
        "app.ai.client.GeminiClient.generate_raw",
        new=_blocked_external_call,
    ), patch(
        "app.services.poi_client.AmapClient.search_poi",
        new=_blocked_external_call,
    ), patch(
        "app.services.amap_route_client.AmapRouteClient.get_route",
        new=_blocked_external_call,
    ):
        for scenario in SCENARIOS:
            for _ in range(runs_per_scenario):
                request = RoutePlanRequest(
                    emotion=scenario["emotion"],
                    user_lat=scenario["user_lat"],
                    user_lng=scenario["user_lng"],
                    time_budget_minutes=scenario["time_budget_minutes"],
                    user_text=scenario["user_text"],
                )
                generator = RecoveryRouteGenerator(AsyncMock())
                started = time.perf_counter()
                try:
                    response = await generator.generate_v2(request)
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    durations.append(elapsed_ms)
                    if not response or not response.routes:
                        failures.append({
                            "scenario": scenario["name"],
                            "reason": "no_route",
                        })
                    elif elapsed_ms >= 10000:
                        failures.append({
                            "scenario": scenario["name"],
                            "reason": "over_10s",
                        })
                    if response and response.degraded:
                        degraded_count += 1
                except Exception as exc:
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    durations.append(elapsed_ms)
                    failures.append({
                        "scenario": scenario["name"],
                        "reason": type(exc).__name__,
                    })

    total_runs = len(SCENARIOS) * runs_per_scenario
    success_count = total_runs - len(failures)
    return {
        "runs": total_runs,
        "p50_ms": round(_percentile(durations, 50), 2),
        "p95_ms": round(_percentile(durations, 95), 2),
        "p99_ms": round(_percentile(durations, 99), 2),
        "success_rate": round(success_count / total_runs, 4) if total_runs else 0.0,
        "failures": failures,
        "degraded_rate": round(degraded_count / total_runs, 4) if total_runs else 0.0,
        "scenarios": [
            {
                "name": item["name"],
                "lat": item["user_lat"],
                "lng": item["user_lng"],
                "fixture_categories": item["fixture_categories"],
            }
            for item in SCENARIOS
        ],
    }


async def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs-per-scenario", type=int, default=2)
    args = parser.parse_args()
    metrics = await run_benchmark(runs_per_scenario=args.runs_per_scenario)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(_main())
