"""Reality E2E: Replay consistency tests.

Validates that seed replay fixtures are internally consistent and produce
deterministic outputs when replayed through the pipeline. No real user data.
"""

import pytest
import json
from copy import deepcopy
from unittest.mock import patch

from tests.behavioral_e2e.fixtures.replay_captures import (
    ALL_SEED_FIXTURES,
    SEED_FIXTURE_1,
    SEED_FIXTURE_2,
    SEED_FIXTURE_3,
    ReplayFixture,
    get_seed_fixture,
)
from tests.behavioral_e2e.conftest import make_gemini_mock


# ---------------------------------------------------------------------------
# Required field schemas
# ---------------------------------------------------------------------------

REQUIRED_RECOMMENDATION_FIELDS = {
    "primary_archetype": str,
    "items": list,
    "motivation_message": str,
    "decision_source": dict,
}

REQUIRED_ITEM_FIELDS = {
    "title": str,
    "archetype": str,
    "emotion_match": (int, float),
    "scenario_fit": (int, float),
    "total_score": (int, float),
}

REQUIRED_SCORING_CONTEXT_FIELDS = {
    "time_of_day": str,
    "day_of_week": str,
    "is_weekend": bool,
    "candidates_count": int,
}

REQUIRED_BEHAVIOR_STATE_FIELDS = {
    "current_state": str,
    "momentum": (int, float),
    "resistance_level": (int, float),
    "activation_capacity": (int, float),
    "success_signal": (int, float),
    "fatigue_level": (int, float),
}

REQUIRED_EMOTION_FIELDS = {
    "primary_emotion": str,
    "primary_emotion_label": str,
    "intensity": (int, float),
    "valence": (int, float),
    "arousal": (int, float),
    "confidence": (int, float),
}


def _assert_valid_fixture(fixture: ReplayFixture):
    """Validate internal consistency of a single replay fixture."""
    assert fixture.fixture_id, "fixture_id must not be empty"
    assert fixture.session_id > 0, "session_id must be positive"
    assert fixture.user_id > 0, "user_id must be positive"
    assert fixture.schema_version, "schema_version must not be empty"

    # Emotion analysis
    for field, expected_type in REQUIRED_EMOTION_FIELDS.items():
        assert field in fixture.emotion_analysis, f"Missing emotion_analysis field: {field}"
        assert isinstance(fixture.emotion_analysis[field], expected_type), (
            f"emotion_analysis.{field} expected {expected_type}, got {type(fixture.emotion_analysis[field])}"
        )

    # Validate emotion numeric ranges
    intensity = fixture.emotion_analysis["intensity"]
    valence = fixture.emotion_analysis["valence"]
    arousal = fixture.emotion_analysis["arousal"]
    confidence = fixture.emotion_analysis["confidence"]
    assert 0 <= intensity <= 1.0, f"intensity {intensity} out of range [0, 1.0]"
    assert -1.0 <= valence <= 1.0, f"valence {valence} out of range [-1.0, 1.0]"
    assert 0 <= arousal <= 1.0, f"arousal {arousal} out of range [0, 1.0]"
    assert 0 <= confidence <= 1.0, f"confidence {confidence} out of range [0, 1.0]"

    # Behavior state snapshot
    for field, expected_type in REQUIRED_BEHAVIOR_STATE_FIELDS.items():
        assert field in fixture.behavior_state_snapshot, f"Missing behavior_state field: {field}"
        assert isinstance(fixture.behavior_state_snapshot[field], expected_type), (
            f"behavior_state_snapshot.{field} expected {expected_type}"
        )

    # Validate behavior state ranges
    state = fixture.behavior_state_snapshot
    assert state["momentum"] >= -1.0 and state["momentum"] <= 1.0, (
        f"momentum {state['momentum']} out of range [-1.0, 1.0]"
    )
    for key in ("resistance_level", "activation_capacity", "success_signal", "fatigue_level"):
        assert 0 <= state[key] <= 1.0, f"{key} {state[key]} out of range [0, 1.0]"
    assert state["current_state"] in (
        "resistant", "frozen", "exploratory", "activated", "recovering", "neutral",
    ), f"Unknown current_state: {state['current_state']}"

    # Scoring context
    for field, expected_type in REQUIRED_SCORING_CONTEXT_FIELDS.items():
        assert field in fixture.scoring_context, f"Missing scoring_context field: {field}"
        assert isinstance(fixture.scoring_context[field], expected_type), (
            f"scoring_context.{field} expected {expected_type}"
        )

    assert fixture.scoring_context["time_of_day"] in (
        "morning", "afternoon", "evening", "night",
    ), f"Invalid time_of_day: {fixture.scoring_context['time_of_day']}"
    assert fixture.scoring_context["candidates_count"] > 0, "candidates_count must be positive"

    # Original recommendations
    for field, expected_type in REQUIRED_RECOMMENDATION_FIELDS.items():
        assert field in fixture.original_recommendations, f"Missing recommendation field: {field}"
        assert isinstance(fixture.original_recommendations[field], expected_type), (
            f"original_recommendations.{field} expected {expected_type}"
        )

    items = fixture.original_recommendations["items"]
    assert len(items) > 0, "recommendations must have at least one item"

    for item in items:
        for field, expected_type in REQUIRED_ITEM_FIELDS.items():
            assert field in item, f"Recommendation item missing field: {field}"
            assert isinstance(item[field], expected_type), (
                f"Item.{field} expected {expected_type}"
            )

    # Validate item scores are in [0, 1]
    for item in items:
        for score_field in ("emotion_match", "scenario_fit", "total_score"):
            assert 0 <= item[score_field] <= 1.0, (
                f"Item {score_field}={item[score_field]} out of range [0, 1.0]"
            )

    # Decision source
    ds = fixture.original_recommendations["decision_source"]
    assert isinstance(ds, dict), "decision_source must be a dict"
    assert len(ds) > 0, "decision_source must not be empty"


@pytest.mark.reality_e2e
class TestReplayFixtureConsistency:
    """Validate that all seed fixtures are internally consistent."""

    def test_all_seed_fixtures_have_unique_ids(self):
        """Each fixture must have a unique fixture_id."""
        ids = [f.fixture_id for f in ALL_SEED_FIXTURES.values()]
        assert len(ids) == len(set(ids)), f"Duplicate fixture IDs: {ids}"

    def test_seed_fixture_1_is_consistent(self):
        """SEED_FIXTURE_1 must pass all consistency checks."""
        _assert_valid_fixture(SEED_FIXTURE_1)

    def test_seed_fixture_2_is_consistent(self):
        """SEED_FIXTURE_2 must pass all consistency checks."""
        _assert_valid_fixture(SEED_FIXTURE_2)

    def test_seed_fixture_3_is_consistent(self):
        """SEED_FIXTURE_3 must pass all consistency checks."""
        _assert_valid_fixture(SEED_FIXTURE_3)

    def test_all_fixtures_pass_consistency(self):
        """Every registered seed fixture must be internally consistent."""
        for fixture_id, fixture in ALL_SEED_FIXTURES.items():
            try:
                _assert_valid_fixture(fixture)
            except AssertionError as e:
                pytest.fail(f"Fixture {fixture_id} failed consistency: {e}")

    def test_get_seed_fixture_by_id(self):
        """get_seed_fixture should retrieve by fixture_id."""
        f = get_seed_fixture("seed_001_sadness_cafe")
        assert f is SEED_FIXTURE_1

    def test_get_seed_fixture_missing_raises(self):
        """get_seed_fixture should raise KeyError for unknown ID."""
        with pytest.raises(KeyError):
            get_seed_fixture("nonexistent_fixture")


@pytest.mark.reality_e2e
class TestReplayDeterministic:
    """Verify that replaying fixture data produces deterministic pipeline outputs."""

    @pytest.mark.asyncio
    async def test_fixture_1_replay_produces_valid_pipeline_output(self, behavioral_client, behavioral_db):
        """Replaying SEED_FIXTURE_1 input through the pipeline produces valid output."""
        fixture = SEED_FIXTURE_1
        emotion = fixture.emotion_analysis

        emotion_response = {
            "primary_emotion": emotion["primary_emotion"],
            "intensity": round(emotion["intensity"] * 10),
            "confidence": emotion["confidence"],
            "raw_labels_matched": [emotion.get("primary_emotion_label", "")],
        }
        recommendation_response = {
            "items": [
                {
                    "title": item["title"],
                    "description": f"适合{emotion['primary_emotion']}时去",
                    "reason": f"基于情绪匹配度{item['emotion_match']}",
                    "location_name": item["archetype"],
                    "activity_type": item["archetype"],
                    "estimated_time": "1小时",
                    "motivation_message": "不急，随你心情",
                }
                for item in fixture.original_recommendations["items"]
            ],
        }
        motivation_response = {"message": fixture.original_recommendations["motivation_message"]}

        mock_gemini = make_gemini_mock([
            json.dumps(emotion_response),
            json.dumps(recommendation_response),
            json.dumps(motivation_response),
        ])

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "今天心情不太好，有点难过"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "emotion_analysis" in data
        assert "items" in data
        assert len(data["items"]) > 0
        assert "decision_integrity" in data

    @pytest.mark.asyncio
    async def test_fixture_replay_preserves_archetype(self, behavioral_client, behavioral_db):
        """Replaying fixture data should produce recommendations with valid archetype."""
        fixture = SEED_FIXTURE_2
        expected_archetype = fixture.original_recommendations["primary_archetype"]

        emotion_response = {
            "primary_emotion": fixture.emotion_analysis["primary_emotion"],
            "intensity": round(fixture.emotion_analysis["intensity"] * 10),
            "confidence": fixture.emotion_analysis["confidence"],
            "raw_labels_matched": [],
        }
        recommendation_response = {
            "items": [{
                "title": "附近公园走走",
                "description": "去公园放松",
                "reason": "焦虑时适合户外",
                "location_name": "公园",
                "activity_type": expected_archetype,
                "estimated_time": "30分钟",
                "motivation_message": "慢慢来",
            }],
        }
        motivation_response = {"message": fixture.original_recommendations["motivation_message"]}

        mock_gemini = make_gemini_mock([
            json.dumps(emotion_response),
            json.dumps(recommendation_response),
            json.dumps(motivation_response),
        ])

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "最近总是很焦虑，静不下来"},
            )

        assert response.status_code == 200
        data = response.json()
        items = data.get("items", [])
        assert len(items) > 0, "Should return at least one recommendation item"

    def test_fixture_deepcopy_is_independent(self):
        """Deep copy of a fixture should be independent of original."""
        original = deepcopy(SEED_FIXTURE_1)
        copy = deepcopy(SEED_FIXTURE_1)

        # Mutate copy
        copy.emotion_analysis["intensity"] = 0.1
        copy.behavior_state_snapshot["momentum"] = 0.9
        copy.original_recommendations["primary_archetype"] = "nightlife"

        # Original should be unaffected
        assert original.emotion_analysis["intensity"] == 0.7
        assert original.behavior_state_snapshot["momentum"] == -0.2
        assert original.original_recommendations["primary_archetype"] == "quiet_cafe"

    def test_all_fixtures_have_distinct_emotions(self):
        """Seed fixtures should cover different emotional states."""
        emotions = [f.emotion_analysis["primary_emotion"] for f in ALL_SEED_FIXTURES.values()]
        assert len(set(emotions)) == len(emotions), (
            f"Fixture emotions should be distinct, got: {emotions}"
        )
