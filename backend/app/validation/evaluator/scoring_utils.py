"""Reusable scoring utilities extracted from RouteOptimizer."""

from __future__ import annotations

import math

from app.services.poi_universe.models import UnifiedPOI
from app.services.ugc.models import UGCFeatureVector


def score_emotion_fit(
    stops: list[UnifiedPOI],
    required_scene_types: list[str] | None = None,
    forbidden_scene_types: list[str] | None = None,
    emotion_features_target: dict[str, float] | None = None,
) -> float:
    """Score emotion fit of a route against expected scene/emotion requirements."""
    if not stops:
        return 0.0

    score = 0.5  # base

    # Scene type matching
    if required_scene_types:
        stop_scenes = {s.scene_id for s in stops if s.scene_id}
        matched = len(stop_scenes & set(required_scene_types))
        score = matched / max(len(required_scene_types), 1)

    # Penalty for forbidden scenes
    if forbidden_scene_types:
        stop_scenes = {s.scene_id for s in stops if s.scene_id}
        forbidden_hits = len(stop_scenes & set(forbidden_scene_types))
        score -= forbidden_hits * 0.2

    return max(0.0, min(1.0, score))


def score_constraint_fit(
    stops: list[UnifiedPOI],
    budget_yuan: int | None = None,
    duration_minutes: int | None = None,
    queue_tolerance: str | None = None,
    walking_preference: str | None = None,
) -> float:
    """Score how well a route satisfies user constraints."""
    if not stops:
        return 0.0

    scores: list[float] = []

    # Budget fit
    if budget_yuan is not None and budget_yuan > 0:
        price_map = {"$": 30, "$$": 80, "$$$": 200}
        total_cost = sum(
            price_map.get(s.price_level or "$$", 80) for s in stops
        )
        ratio = total_cost / budget_yuan
        budget_score = max(0.0, 1.0 - max(0, ratio - 1.0))
        scores.append(budget_score)

    # Duration fit (30 min per stop + walk estimates)
    if duration_minutes is not None and duration_minutes > 0:
        est_time = len(stops) * 30  # rough: 30 min per stop
        for i in range(len(stops) - 1):
            d = _haversine_km(stops[i].lat, stops[i].lng, stops[i + 1].lat, stops[i + 1].lng)
            est_time += int(d * 1000 / 80)  # ~80m/min
        ratio = est_time / duration_minutes
        time_score = max(0.0, 1.0 - max(0, ratio - 1.0))
        scores.append(time_score)

    # Queue tolerance fit
    if queue_tolerance is not None and stops:
        tol_map = {"none": 0.2, "low": 0.4, "moderate": 0.7, "high": 0.9}
        threshold = tol_map.get(queue_tolerance, 0.7)
        avg_risk = sum(
            (s.ugc_features.wait_risk if s.ugc_features else 0.3) for s in stops
        ) / len(stops)
        queue_score = 1.0 if avg_risk <= threshold else max(0.0, 1.0 - (avg_risk - threshold))
        scores.append(queue_score)

    return sum(scores) / len(scores) if scores else 0.5


def score_diversity(stops: list[UnifiedPOI]) -> float:
    """Score route diversity using normalized entropy of scene types."""
    if len(stops) < 2:
        return 0.0

    scene_counts: dict[str, int] = {}
    for s in stops:
        sid = s.scene_id or "unknown"
        scene_counts[sid] = scene_counts.get(sid, 0) + 1

    n = len(stops)
    entropy = 0.0
    for count in scene_counts.values():
        p = count / n
        if p > 0:
            entropy -= p * math.log2(p)

    max_entropy = math.log2(n) if n > 1 else 1.0
    return entropy / max_entropy if max_entropy > 0 else 0.0


def score_ugc_alignment(
    stops: list[UnifiedPOI],
    target_quiet: float | None = None,
    target_recovery: float | None = None,
    target_solo: float | None = None,
) -> float:
    """Score how well stops' UGC features align with target atmosphere."""
    if not stops:
        return 0.0

    scores: list[float] = []
    for stop in stops:
        ugc = stop.ugc_features
        if ugc is None:
            scores.append(0.5)
            continue

        stop_scores: list[float] = []
        if target_quiet is not None:
            stop_scores.append(1.0 - abs(ugc.quiet_score - target_quiet))
        if target_recovery is not None:
            stop_scores.append(1.0 - abs(ugc.recovery_value - target_recovery))
        if target_solo is not None:
            stop_scores.append(1.0 - abs(ugc.solo_friendly - target_solo))

        if stop_scores:
            scores.append(sum(stop_scores) / len(stop_scores))
        else:
            # Default: high recovery value + low wait risk = good
            scores.append(ugc.recovery_value * 0.6 + (1 - ugc.wait_risk) * 0.4)

    return sum(scores) / len(scores)


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
