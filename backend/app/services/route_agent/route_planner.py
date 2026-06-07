"""LLMRoutePlanner — LLM-driven route planning with recovery curve constraints.

Replaces greedy RouteBuilder with LLM reasoning that generates 3 route
candidates, each with explanations for why stops are ordered as they are.
Falls back to RouteBuilder on LLM failure.
"""

from __future__ import annotations

import time
from pathlib import Path

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.ai.client import GeminiClient
from app.ai.parser import _extract_json
from app.domain.emotion.recovery_sequence import (
    RecoverySequenceDomain,
    get_recovery_curve,
)
from app.schemas.place_scene import PlaceMatchResult
from app.schemas.route import (
    LLMRouteCandidate,
    LLMRouteStopCandidate,
    ParsedIntent,
)
from app.services.route_planner.scene_profile import get_scene_profile, to_emotion_profile

logger = structlog.get_logger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "route_planning.txt"

# Strategies for the 3 routes
STRATEGIES = ["recovery_focused", "preference_aligned", "exploratory"]


def _load_prompt_template() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def _build_candidate_poi_section(
    candidates: dict[str, list[PlaceMatchResult]],
    user_lat: float,
    user_lng: float,
) -> str:
    """Format candidate POIs as structured text for the LLM prompt."""
    import math

    lines = []
    for stop_type, places in candidates.items():
        lines.append(f"\n### {stop_type}")
        for p in places[:8]:  # Limit to top 8 per type to control prompt size
            dist_m = _haversine(user_lat, user_lng, p.latitude, p.longitude)
            dist_km = round(dist_m / 1000, 1)
            profile = get_scene_profile(p.scene_id or stop_type)
            tags = to_emotion_profile(profile)
            tag_str = ", ".join(
                f"{k}={v:.1f}" for k, v in sorted(tags.items()) if v >= 0.6
            )
            lines.append(
                f"- [{p.place_id}] {p.place_name} "
                f"(scene={p.scene_id}, dist={dist_km}km, "
                f"score={p.match_score:.2f}"
                f"{f', tags=[{tag_str}]' if tag_str else ''})"
            )
    return "\n".join(lines) if lines else "（无候选地点）"


def _haversine(lat1, lng1, lat2, lng2):
    import math
    R = 6_371_000
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    return int(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def _build_preference_summary(
    preference_profile: dict[str, float] | None,
) -> str:
    """Format preference profile as summary text for the prompt."""
    if not preference_profile:
        return "暂无历史偏好数据"

    sorted_prefs = sorted(
        preference_profile.items(), key=lambda x: x[1], reverse=True
    )
    lines = ["用户历史偏好（按频率排序）："]
    for key, weight in sorted_prefs[:5]:
        lines.append(f"- {key}: {weight:.2f}")
    return "\n".join(lines)


def _build_phase_affinity_section(curve: RecoverySequenceDomain) -> str:
    """Format phase scene affinity for the prompt."""
    lines = []
    for phase in curve.phases:
        top_scenes = sorted(
            phase.scene_affinity.items(), key=lambda x: x[1], reverse=True
        )[:5]
        scene_str = ", ".join(f"{s}({v:.1f})" for s, v in top_scenes)
        lines.append(f"- {phase.phase.value}: {phase.emotion_target} → {scene_str}")
    return "\n".join(lines)


def _build_prompt(
    intent: ParsedIntent,
    candidates: dict[str, list[PlaceMatchResult]],
    recovery_curve: RecoverySequenceDomain,
    preference_profile: dict[str, float] | None,
    user_lat: float,
    user_lng: float,
) -> str:
    """Render the route planning prompt."""
    template = _load_prompt_template()

    phases_str = " → ".join(p.phase.value for p in recovery_curve.phases)

    replacements = {
        "{{mood}}": intent.mood,
        "{{primary_goal}}": intent.primary_goal,
        "{{duration_minutes}}": str(intent.duration_minutes),
        "{{travel_radius_km}}": str(intent.travel_radius_km),
        "{{food_required}}": "是" if intent.food_required else "否",
        "{{queue_tolerance}}": intent.queue_tolerance,
        "{{walking_preference}}": intent.walking_preference,
        "{{budget_level}}": intent.budget_level,
        "{{companions}}": intent.companions,
        "{{must_have}}": ", ".join(intent.must_have) if intent.must_have else "无",
        "{{avoid}}": ", ".join(intent.avoid) if intent.avoid else "无",
        "{{recovery_sequence_description}}": recovery_curve.description,
        "{{recovery_phases}}": phases_str,
        "{{phase_scene_affinity}}": _build_phase_affinity_section(recovery_curve),
        "{{preference_summary}}": _build_preference_summary(preference_profile),
        "{{candidate_pois}}": _build_candidate_poi_section(
            candidates, user_lat, user_lng
        ),
    }

    result = template
    for key, value in replacements.items():
        result = result.replace(key, value)
    return result


def _validate_route_output(
    raw_routes: list[dict],
    valid_place_ids: set[int],
) -> list[LLMRouteCandidate]:
    """Validate and filter LLM route output.

    Filters out stops with invalid place_ids and routes with < 2 stops.
    """
    validated = []

    for route_data in raw_routes:
        stops = route_data.get("stop_sequence", [])
        if not isinstance(stops, list):
            continue

        valid_stops = []
        for stop in stops:
            pid = stop.get("place_id")
            if pid is None or int(pid) not in valid_place_ids:
                continue
            valid_stops.append(
                LLMRouteStopCandidate(
                    place_id=int(pid),
                    place_name=str(stop.get("place_name", "")),
                    stop_type=str(stop.get("stop_type", "")),
                    scene_id=str(stop.get("scene_id", "")),
                    reasoning=str(stop.get("reasoning", "")),
                    estimated_dwell_minutes=_clamp(
                        int(stop.get("estimated_dwell_minutes", 30)), 15, 60
                    ),
                )
            )

        if len(valid_stops) >= 2:
            validated.append(
                LLMRouteCandidate(
                    stop_sequence=valid_stops,
                    reasoning=str(route_data.get("overall_reasoning", "")),
                    strategy=str(route_data.get("strategy", "recovery_focused")),
                )
            )

    return validated


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))


class LLMRoutePlanner:
    """LLM-driven route planner with recovery curve constraints.

    Generates 3 route candidates with explanations, each following a
    different strategy (recovery_focused, preference_aligned, exploratory).
    Falls back to greedy RouteBuilder on LLM failure.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self._gemini: GeminiClient | None = None

    def _get_client(self) -> GeminiClient:
        if self._gemini is None:
            self._gemini = GeminiClient()
        return self._gemini

    def _can_use_llm(self) -> bool:
        settings = get_settings()
        if settings.AI_PROVIDER == "openai_compatible":
            return bool(settings.AI_API_KEY and settings.AI_API_BASE_URL)
        return bool(settings.GEMINI_API_KEY)

    async def plan(
        self,
        intent: ParsedIntent,
        candidates: dict[str, list[PlaceMatchResult]],
        recovery_curve: RecoverySequenceDomain,
        preference_profile: dict[str, float] | None = None,
        user_lat: float = 39.9042,
        user_lng: float = 116.4074,
    ) -> tuple[list[LLMRouteCandidate], bool]:
        """Plan routes using LLM with recovery curve constraints.

        Args:
            intent: Parsed user intent.
            candidates: stop_type → list of candidate POIs.
            recovery_curve: Emotion recovery sequence as hard constraint.
            preference_profile: Optional place_type → weight mapping.
            user_lat: User latitude.
            user_lng: User longitude.

        Returns:
            Tuple of (route_candidates, used_llm).
        """
        # Build set of valid place_ids for validation
        valid_place_ids: set[int] = set()
        for places in candidates.values():
            for p in places:
                valid_place_ids.add(p.place_id)

        if not valid_place_ids:
            logger.warning("route_planner.no_candidates")
            return [], False

        if not self._can_use_llm():
            logger.info("route_planner.no_api_key", fallback_to_rules=True)
            return [], False

        start = time.monotonic()

        try:
            client = self._get_client()
            prompt = _build_prompt(
                intent, candidates, recovery_curve,
                preference_profile, user_lat, user_lng,
            )
            raw_text = await client.generate_raw(prompt)
            raw_json = _extract_json(raw_text)

            raw_routes = raw_json.get("routes", [])
            if not isinstance(raw_routes, list):
                raise ValueError("Expected 'routes' array in LLM output")

            route_candidates = _validate_route_output(raw_routes, valid_place_ids)

            elapsed = int((time.monotonic() - start) * 1000)

            if not route_candidates:
                logger.warning(
                    "route_planner.llm.no_valid_routes",
                    elapsed_ms=elapsed,
                    fallback_to_rules=True,
                )
                return [], False

            logger.info(
                "route_planner.llm.success",
                route_count=len(route_candidates),
                strategies=[r.strategy for r in route_candidates],
                elapsed_ms=elapsed,
                fallback_to_rules=False,
            )
            return route_candidates, True

        except Exception as e:
            elapsed = int((time.monotonic() - start) * 1000)
            logger.warning(
                "route_planner.llm.failed",
                error=str(e),
                elapsed_ms=elapsed,
                fallback_to_rules=True,
            )
            return [], False
