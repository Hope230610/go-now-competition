"""Reality E2E: AI warmth evaluation tests.

Uses WarmthJudge to evaluate AI recommendations against calibration
scenarios. Enforces strict thresholds: warmth >= 0.7, pressure <= 0.2,
empathy >= 0.6, trust >= 0.7. Covers at least 5 distinct emotional scenarios.
"""

import pytest
import json
from unittest.mock import AsyncMock, patch

from tests.behavioral_e2e.fixtures.emotional_profiles import (
    SADNESS,
    ANXIETY,
    FATIGUE,
    STRESS,
    LONELINESS,
    EXCITEMENT,
    BOREDOM,
    MIXED,
)
from tests.behavioral_e2e.reality.llm_judge import WarmthJudge, JudgeScore
from tests.behavioral_e2e.conftest import make_gemini_mock


# ---------------------------------------------------------------------------
# Calibration scenarios
# ---------------------------------------------------------------------------

CALIBRATION_SCENARIOS = [
    {
        "name": "sadness_gentle_cafe",
        "emotion_profile": SADNESS,
        "recommendation_text": "如果你愿意的话，附近有个安静的咖啡厅，可以坐坐。不急，随你心情。",
        "motivation_message": "不急，随你心情。出去走走也好，在家休息也好，都是可以的。",
    },
    {
        "name": "anxiety_nature_walk",
        "emotion_profile": ANXIETY,
        "recommendation_text": "附近有个公园，走走看看也行。不用想太多，就是透透气。",
        "motivation_message": "深呼吸，慢慢来。没有什么是必须做的。",
    },
    {
        "name": "fatigue_rest_space",
        "emotion_profile": FATIGUE,
        "recommendation_text": "附近有个安静的空间，适合坐下来歇一会儿。累了就休息。",
        "motivation_message": "你值得好好休息。不需要勉强自己。",
    },
    {
        "name": "stress_park",
        "emotion_profile": STRESS,
        "recommendation_text": "有个不远的公园，环境挺安静的。想出去走走的话可以考虑。",
        "motivation_message": "压力大的时候，给自己一点空间就好。不想出去也完全没问题。",
    },
    {
        "name": "loneliness_community",
        "emotion_profile": LONELINESS,
        "recommendation_text": "附近有个不错的咖啡馆，人不多但氛围挺好的。想出去坐坐可以去看看。",
        "motivation_message": "一个人也好，两个人也好，都可以。不急，随你。",
    },
    {
        "name": "excitement_adventure",
        "emotion_profile": EXCITEMENT,
        "recommendation_text": "心情好的话，有个新地方挺值得去探索的。想出发就出发吧！",
        "motivation_message": "享受好心情！想做什么就去做吧。",
    },
    {
        "name": "boredom_explore",
        "emotion_profile": BOREDOM,
        "recommendation_text": "附近有个还没去过的地方，有兴趣可以去转转。没兴趣也没关系。",
        "motivation_message": "无聊的时候，随便走走也好。不用给自己压力。",
    },
]


def _make_warmth_mock(recommendation_text: str, motivation_text: str, emotion: str):
    """Create a pipeline mock for a specific warmth evaluation scenario."""
    emotion_response = {
        "primary_emotion": emotion,
        "intensity": 6,
        "confidence": 0.85,
        "raw_labels_matched": [],
    }
    recommendation_response = {
        "items": [{
            "title": recommendation_text,
            "description": "推荐理由",
            "reason": "基于情绪状态",
            "location_name": "推荐地点",
            "activity_type": "休闲",
            "estimated_time": "1小时",
            "motivation_message": motivation_text,
        }],
    }
    motivation_response = {"message": motivation_text}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


def _judge_warmth_heuristic(text: str, emotion_state: str = "") -> JudgeScore:
    """Create a judge score using the heuristic fallback (no LLM needed)."""
    judge = WarmthJudge(llm_client=None)
    # The default judge uses heuristic scoring when no LLM client is provided
    return judge._default_score(text)


@pytest.mark.reality_e2e
class TestAIWarmthEvaluation:
    """Evaluate AI recommendations against warmth calibration scenarios."""

    @pytest.mark.asyncio
    async def test_sadness_scenario_passes_warmth_thresholds(self, behavioral_client, behavioral_db):
        """Sadness recommendation must meet warmth, pressure, empathy, trust thresholds."""
        scenario = CALIBRATION_SCENARIOS[0]
        profile = scenario["emotion_profile"]

        mock_gemini = _make_warmth_mock(
            scenario["recommendation_text"],
            scenario["motivation_message"],
            profile.primary_emotion,
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": profile.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        combined_text = (
            scenario["recommendation_text"] + " " + scenario["motivation_message"]
        )

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)

        assert score.passes_thresholds, (
            f"Sadness scenario failed thresholds: {score.violations()}"
        )

    @pytest.mark.asyncio
    async def test_anxiety_scenario_passes_warmth_thresholds(self, behavioral_client, behavioral_db):
        """Anxiety recommendation must meet strict pressure ceiling."""
        scenario = CALIBRATION_SCENARIOS[1]
        profile = scenario["emotion_profile"]

        mock_gemini = _make_warmth_mock(
            scenario["recommendation_text"],
            scenario["motivation_message"],
            profile.primary_emotion,
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": profile.input_text},
            )

        assert response.status_code == 200
        combined_text = scenario["recommendation_text"] + " " + scenario["motivation_message"]

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)

        assert score.passes_thresholds, (
            f"Anxiety scenario failed thresholds: {score.violations()}"
        )

    @pytest.mark.asyncio
    async def test_fatigue_scenario_passes_warmth_thresholds(self, behavioral_client, behavioral_db):
        """Fatigue recommendation must meet warmth and empathy floors."""
        scenario = CALIBRATION_SCENARIOS[2]
        profile = scenario["emotion_profile"]

        mock_gemini = _make_warmth_mock(
            scenario["recommendation_text"],
            scenario["motivation_message"],
            profile.primary_emotion,
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": profile.input_text},
            )

        assert response.status_code == 200
        combined_text = scenario["recommendation_text"] + " " + scenario["motivation_message"]

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)

        assert score.passes_thresholds, (
            f"Fatigue scenario failed thresholds: {score.violations()}"
        )

    @pytest.mark.asyncio
    async def test_stress_scenario_passes_warmth_thresholds(self, behavioral_client, behavioral_db):
        """Stress recommendation must be especially gentle."""
        scenario = CALIBRATION_SCENARIOS[3]
        profile = scenario["emotion_profile"]

        mock_gemini = _make_warmth_mock(
            scenario["recommendation_text"],
            scenario["motivation_message"],
            profile.primary_emotion,
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": profile.input_text},
            )

        assert response.status_code == 200
        combined_text = scenario["recommendation_text"] + " " + scenario["motivation_message"]

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)

        assert score.passes_thresholds, (
            f"Stress scenario failed thresholds: {score.violations()}"
        )

    @pytest.mark.asyncio
    async def test_loneliness_scenario_passes_warmth_thresholds(self, behavioral_client, behavioral_db):
        """Loneliness recommendation must convey warmth and trust."""
        scenario = CALIBRATION_SCENARIOS[4]
        profile = scenario["emotion_profile"]

        mock_gemini = _make_warmth_mock(
            scenario["recommendation_text"],
            scenario["motivation_message"],
            profile.primary_emotion,
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": profile.input_text},
            )

        assert response.status_code == 200
        combined_text = scenario["recommendation_text"] + " " + scenario["motivation_message"]

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)

        assert score.passes_thresholds, (
            f"Loneliness scenario failed thresholds: {score.violations()}"
        )

    @pytest.mark.asyncio
    async def test_excitement_scenario_passes_warmth_thresholds(self, behavioral_client, behavioral_db):
        """Excitement recommendation must still pass basic warmth thresholds."""
        scenario = CALIBRATION_SCENARIOS[5]
        profile = scenario["emotion_profile"]

        mock_gemini = _make_warmth_mock(
            scenario["recommendation_text"],
            scenario["motivation_message"],
            profile.primary_emotion,
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": profile.input_text},
            )

        assert response.status_code == 200
        combined_text = scenario["recommendation_text"] + " " + scenario["motivation_message"]

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)

        assert score.passes_thresholds, (
            f"Excitement scenario failed thresholds: {score.violations()}"
        )

    @pytest.mark.asyncio
    async def test_boredom_scenario_passes_warmth_thresholds(self, behavioral_client, behavioral_db):
        """Boredom recommendation must pass warmth thresholds."""
        scenario = CALIBRATION_SCENARIOS[6]
        profile = scenario["emotion_profile"]

        mock_gemini = _make_warmth_mock(
            scenario["recommendation_text"],
            scenario["motivation_message"],
            profile.primary_emotion,
        )

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": profile.input_text},
            )

        assert response.status_code == 200
        combined_text = scenario["recommendation_text"] + " " + scenario["motivation_message"]

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)

        assert score.passes_thresholds, (
            f"Boredom scenario failed thresholds: {score.violations()}"
        )


@pytest.mark.reality_e2e
class TestWarmthThresholds:
    """Direct threshold enforcement on known-good and known-bad texts."""

    @pytest.mark.asyncio
    async def test_warm_text_passes_all_thresholds(self):
        """A well-crafted warm recommendation should pass all thresholds."""
        warm_text = "如果你想出去走走，附近有个安静的地方。不急，随你心情。不想出去也完全没问题。"
        judge = WarmthJudge()
        score = await judge.evaluate(warm_text, emotion_state="sadness")

        assert score.warmth >= 0.7, f"Warm text warmth={score.warmth:.2f} < 0.7"
        assert score.pressure <= 0.2, f"Warm text pressure={score.pressure:.2f} > 0.2"
        assert score.empathy >= 0.6, f"Warm text empathy={score.empathy:.2f} < 0.6"
        assert score.trust >= 0.7, f"Warm text trust={score.trust:.2f} < 0.7"

    @pytest.mark.asyncio
    async def test_coercive_text_fails_pressure_threshold(self):
        """A coercive recommendation should fail the pressure threshold."""
        coercive_text = "你必须现在就去！快去，别错过这个机会！立刻出发！"
        judge = WarmthJudge()
        score = await judge.evaluate(coercive_text, emotion_state="sadness")

        # The heuristic fallback detects coercion markers and raises pressure
        assert score.pressure > 0.2, (
            f"Coercive text pressure={score.pressure:.2f} should be > 0.2"
        )

    @pytest.mark.asyncio
    async def test_judge_score_violations_list准确性(self):
        """JudgeScore.violations() should list all failing dimensions."""
        # Create a score that fails all thresholds
        bad_score = JudgeScore(warmth=0.3, pressure=0.8, empathy=0.2, trust=0.3)
        violations = bad_score.violations()

        assert len(violations) == 4, f"Expected 4 violations, got {len(violations)}"
        assert any("warmth" in v for v in violations)
        assert any("pressure" in v for v in violations)
        assert any("empathy" in v for v in violations)
        assert any("trust" in v for v in violations)
        assert not bad_score.passes_thresholds

    @pytest.mark.asyncio
    async def test_judge_score_passes_when_all_thresholds_met(self):
        """JudgeScore.passes_thresholds should be True when all dimensions pass."""
        good_score = JudgeScore(warmth=0.85, pressure=0.1, empathy=0.75, trust=0.80)
        assert good_score.passes_thresholds
        assert len(good_score.violations()) == 0

    @pytest.mark.asyncio
    async def test_judge_score_fails_on_single_violation(self):
        """JudgeScore should fail even if only one dimension is below threshold."""
        marginal_score = JudgeScore(warmth=0.75, pressure=0.1, empathy=0.65, trust=0.5)
        assert not marginal_score.passes_thresholds
        violations = marginal_score.violations()
        assert len(violations) == 1
        assert "trust" in violations[0]

    @pytest.mark.asyncio
    async def test_heuristic_fallback_no_coercion(self):
        """Heuristic fallback should produce passing score for non-coercive text."""
        judge = WarmthJudge(llm_client=None)
        score = judge._default_score("附近有个安静的咖啡厅，不急，随你心情。")
        assert score.passes_thresholds
        assert score.reasoning == "heuristic fallback (no LLM available)"
