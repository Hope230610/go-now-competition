"""AI output normalize layer — ensures LLM output conforms to expected schema."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

SCHEMA_VERSION = "v1"


def normalize_emotion_analysis(data: dict) -> dict:
    """Normalize emotion analysis output to match schema v1."""
    normalized = {
        "primary_emotion": str(data.get("primary_emotion", "neutral")),
        "primary_emotion_label": str(data.get("primary_emotion_label", "未知")),
        "secondary_emotion": data.get("secondary_emotion"),
        "secondary_emotion_label": data.get("secondary_emotion_label"),
        "intensity": _clamp_float(data.get("intensity", 0.5), 0.0, 1.0),
        "valence": _clamp_float_optional(data.get("valence"), -1.0, 1.0),
        "arousal": _clamp_float_optional(data.get("arousal"), 0.0, 1.0),
        "confidence": _clamp_float(data.get("confidence", 0.5), 0.0, 1.0),
        "analysis_result": data.get("analysis_result", {}),
        "potential_needs": _normalize_potential_needs(data.get("potential_needs")),
        "_schema_version": SCHEMA_VERSION,
    }
    return normalized


def normalize_recommendation(data: dict) -> dict:
    """Normalize recommendation output to match schema v1."""
    items = data.get("items", [])
    if not isinstance(items, list):
        items = []

    normalized_items = []
    for i, item in enumerate(items):
        if isinstance(item, str):
            item = {"reason": item}
        normalized_items.append({
            "ranking_position": i + 1,
            "place_name": str(item.get("place_name", f"Place {i + 1}")),
            "place_type": str(item.get("place_type", "unknown")),
            "reason": str(item.get("reason", "")),
            "emotion_match_score": _clamp_float(item.get("emotion_match_score", 0.5), 0.0, 1.0),
            "scenario_fit_score": _clamp_float(item.get("scenario_fit_score", 0.5), 0.0, 1.0),
            "confidence": _clamp_float(item.get("confidence", 0.5), 0.0, 1.0),
        })

    return {
        "strategy_used": str(data.get("strategy_used", "general")),
        "items": normalized_items,
        "motivation_message": str(data.get("motivation_message", "")),
        "style": str(data.get("style", "gentle")),
        "_schema_version": SCHEMA_VERSION,
    }


def normalize_motivation_message(data: dict) -> dict:
    """Normalize motivation message output to match schema v1."""
    return {
        "message_text": str(data.get("message_text", data.get("message", ""))),
        "style": str(data.get("style", "gentle")),
        "_schema_version": SCHEMA_VERSION,
    }


def _clamp_float(value, min_val: float, max_val: float) -> float:
    """Clamp a value to [min_val, max_val], returning default if invalid."""
    if value is None:
        return (min_val + max_val) / 2
    try:
        v = float(value)
    except (TypeError, ValueError):
        return (min_val + max_val) / 2
    return max(min_val, min(max_val, v))


def _clamp_float_optional(value, min_val: float, max_val: float) -> float | None:
    """Clamp a value to [min_val, max_val], returning None if not provided."""
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return max(min_val, min(max_val, v))


def _normalize_potential_needs(data) -> dict:
    """Normalize potential_needs to expected dict format."""
    if data is None:
        return {"items": [], "reasoning": ""}
    if isinstance(data, list):
        return {"items": [str(x) for x in data], "reasoning": ""}
    if isinstance(data, dict):
        items = data.get("items", [])
        if isinstance(items, str):
            items = [items]
        return {
            "items": [str(x) for x in items],
            "reasoning": str(data.get("reasoning", "")),
        }
    return {"items": [str(data)], "reasoning": ""}
