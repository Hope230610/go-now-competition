"""Parser for structured AI output — validates and extracts JSON from Gemini responses."""

import json
import re
import logging

from app.core.exceptions import AISchemaError

logger = logging.getLogger(__name__)


def _extract_json(text: str) -> dict:
    """Extract JSON from LLM response, handling markdown code blocks."""
    text = text.strip()

    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
    if match:
        text = match.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        logger.error("Failed to parse JSON from AI response: %s", e)
        raise AISchemaError(f"Invalid JSON in AI response: {e}")


def _validate_keys(data: dict, required: list[str], context: str):
    missing = [k for k in required if k not in data]
    if missing:
        raise AISchemaError(f"{context} missing required keys: {missing}")


def parse_emotion_analysis(raw_text: str) -> dict:
    data = _extract_json(raw_text)
    _validate_keys(
        data,
        ["primary_emotion", "primary_emotion_label", "intensity", "confidence"],
        "EmotionAnalysis",
    )

    return {
        "primary_emotion": data["primary_emotion"],
        "primary_emotion_label": data["primary_emotion_label"],
        "secondary_emotion": data.get("secondary_emotion"),
        "secondary_emotion_label": data.get("secondary_emotion_label"),
        "intensity": float(data["intensity"]),
        "valence": float(data["valence"]) if data.get("valence") is not None else None,
        "arousal": float(data["arousal"]) if data.get("arousal") is not None else None,
        "confidence": float(data["confidence"]),
        "analysis_result": data,
        "potential_needs": data.get("potential_needs"),
    }


def parse_recommendation(raw_text: str) -> dict:
    data = _extract_json(raw_text)
    _validate_keys(
        data,
        ["strategy_used", "items", "motivation_message"],
        "Recommendation",
    )

    items = data["items"]
    if not isinstance(items, list) or len(items) == 0:
        raise AISchemaError("Recommendation must contain at least one item")

    parsed_items = []
    for i, item in enumerate(items):
        _validate_keys(
            item,
            ["reason", "emotion_match_score", "scenario_fit_score", "confidence"],
            f"RecommendationItem[{i}]",
        )
        parsed_items.append({
            "ranking_position": i + 1,
            "place_name": item.get("place_name", f"Place {i + 1}"),
            "place_type": item.get("place_type", "unknown"),
            "reason": item["reason"],
            "emotion_match_score": float(item["emotion_match_score"]),
            "scenario_fit_score": float(item["scenario_fit_score"]),
            "confidence": float(item["confidence"]),
        })

    return {
        "strategy_used": data["strategy_used"],
        "items": parsed_items,
        "motivation_message": data["motivation_message"],
        "style": data.get("style", "gentle"),
    }


def parse_motivation_message(raw_text: str) -> dict:
    data = _extract_json(raw_text)
    _validate_keys(data, ["message"], "MotivationMessage")

    return {
        "message_text": data["message"],
        "style": data.get("style", "gentle"),
    }
