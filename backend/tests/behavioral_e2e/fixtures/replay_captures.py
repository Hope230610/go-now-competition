"""Replay fixture registry with version tracking.

Contains seed fixtures captured from test pipeline runs.
All data is synthetic — no real user session data.
"""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ReplayFixture:
    """A captured session state for deterministic replay testing."""
    fixture_id: str
    schema_version: str
    captured_at: str
    session_id: int
    user_id: int
    emotion_analysis: dict
    behavior_state_snapshot: dict
    scoring_context: dict
    original_recommendations: dict
    feedback_outcome: dict | None = None


# ---------------------------------------------------------------------------
# Seed fixtures (synthetic)
# ---------------------------------------------------------------------------

SEED_FIXTURE_1 = ReplayFixture(
    fixture_id="seed_001_sadness_cafe",
    schema_version="1.0",
    captured_at="2026-05-27T10:00:00Z",
    session_id=1001,
    user_id=1,
    emotion_analysis={
        "primary_emotion": "sadness",
        "primary_emotion_label": "难过",
        "intensity": 0.7,
        "valence": -0.6,
        "arousal": 0.3,
        "confidence": 0.85,
    },
    behavior_state_snapshot={
        "current_state": "resistant",
        "momentum": -0.2,
        "resistance_level": 0.6,
        "activation_capacity": 0.4,
        "success_signal": 0.3,
        "fatigue_level": 0.5,
    },
    scoring_context={
        "time_of_day": "evening",
        "day_of_week": "Tuesday",
        "is_weekend": False,
        "candidates_count": 8,
    },
    original_recommendations={
        "primary_archetype": "quiet_cafe",
        "items": [
            {"title": "附近咖啡厅坐坐", "archetype": "quiet_cafe", "emotion_match": 0.82, "scenario_fit": 0.75, "total_score": 0.78},
            {"title": "公园散散步", "archetype": "nature_walk", "emotion_match": 0.65, "scenario_fit": 0.60, "total_score": 0.63},
        ],
        "motivation_message": "如果你愿意的话，出去走走也许不错。不急，随你心情。",
        "decision_source": {"emotion_analysis": "llm", "recommendation": "llm", "motivation": "llm"},
    },
    feedback_outcome={
        "satisfaction": 4,
        "mood_after": "better",
        "went_out": True,
    },
)

SEED_FIXTURE_2 = ReplayFixture(
    fixture_id="seed_002_anxiety_nature",
    schema_version="1.0",
    captured_at="2026-05-27T14:00:00Z",
    session_id=1002,
    user_id=2,
    emotion_analysis={
        "primary_emotion": "anxiety",
        "primary_emotion_label": "焦虑",
        "intensity": 0.75,
        "valence": -0.5,
        "arousal": 0.7,
        "confidence": 0.80,
    },
    behavior_state_snapshot={
        "current_state": "frozen",
        "momentum": -0.4,
        "resistance_level": 0.7,
        "activation_capacity": 0.3,
        "success_signal": 0.2,
        "fatigue_level": 0.3,
    },
    scoring_context={
        "time_of_day": "afternoon",
        "day_of_week": "Saturday",
        "is_weekend": True,
        "candidates_count": 10,
    },
    original_recommendations={
        "primary_archetype": "nature_walk",
        "items": [
            {"title": "附近公园走走", "archetype": "nature_walk", "emotion_match": 0.78, "scenario_fit": 0.80, "total_score": 0.79},
            {"title": "安静的咖啡厅", "archetype": "quiet_cafe", "emotion_match": 0.72, "scenario_fit": 0.70, "total_score": 0.71},
        ],
        "motivation_message": "找一个安静的地方待一会儿，不需要做任何决定。",
        "decision_source": {"emotion_analysis": "llm", "recommendation": "llm", "motivation": "llm"},
    },
)

SEED_FIXTURE_3 = ReplayFixture(
    fixture_id="seed_003_boredom_adventure",
    schema_version="1.0",
    captured_at="2026-05-27T18:00:00Z",
    session_id=1003,
    user_id=3,
    emotion_analysis={
        "primary_emotion": "boredom",
        "primary_emotion_label": "无聊",
        "intensity": 0.5,
        "valence": -0.1,
        "arousal": 0.3,
        "confidence": 0.75,
    },
    behavior_state_snapshot={
        "current_state": "exploratory",
        "momentum": 0.1,
        "resistance_level": 0.2,
        "activation_capacity": 0.7,
        "success_signal": 0.5,
        "fatigue_level": 0.1,
    },
    scoring_context={
        "time_of_day": "evening",
        "day_of_week": "Friday",
        "is_weekend": True,
        "candidates_count": 12,
    },
    original_recommendations={
        "primary_archetype": "adventure",
        "items": [
            {"title": "探索新地方", "archetype": "adventure", "emotion_match": 0.70, "scenario_fit": 0.75, "total_score": 0.72},
            {"title": "书店逛逛", "archetype": "bookstore", "emotion_match": 0.65, "scenario_fit": 0.60, "total_score": 0.63},
        ],
        "motivation_message": "有个不错的地方，值得去看看。",
        "decision_source": {"emotion_analysis": "llm", "recommendation": "llm", "motivation": "llm"},
    },
)

ALL_SEED_FIXTURES: dict[str, ReplayFixture] = {
    f.fixture_id: f for f in [SEED_FIXTURE_1, SEED_FIXTURE_2, SEED_FIXTURE_3]
}


def get_seed_fixture(fixture_id: str) -> ReplayFixture:
    """Get a seed fixture by ID. Raises KeyError if not found."""
    return ALL_SEED_FIXTURES[fixture_id]
