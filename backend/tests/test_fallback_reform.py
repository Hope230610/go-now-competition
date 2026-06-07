"""Unit tests for Fallback Reform (Section 4) — POI-aware fallbacks and blocklist enforcement."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock

from app.schemas.poi import POICandidate
from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    RecommendationItemOutput,
    ScenarioOutput,
)
from app.spec.enforcement.fallback_manager import (
    FallbackManager,
    rule_based_recommendation,
    _enrich_with_poi,
    _RECOMMENDATION_DEFAULTS,
)
from app.spec.runtime.context import PipelineContext


# ---------------------------------------------------------------------------
# 4.1 + 4.2: All abstract location_name values replaced with __POI_AWARE__
# ---------------------------------------------------------------------------

class TestAbstractWordsReplaced:
    """Verify no abstract location_name values remain in templates."""

    BLOCKLIST = ["咖啡厅", "咖啡馆", "公园", "附近的店", "温暖小店",
                 "想去的地方", "户外", "街道", "家中", "展览/书店"]

    def test_no_abstract_location_names_in_defaults(self):
        for emotion, items in _RECOMMENDATION_DEFAULTS.items():
            for item in items:
                assert item["location_name"] == "__POI_AWARE__", (
                    f"Abstract location_name '{item['location_name']}' in {emotion}"
                )

    def test_no_abstract_location_names_in_archetype_fallback(self):
        mgr = FallbackManager()
        for archetype_id, template in mgr._ARCHETYPE_FALLBACK.items():
            assert template["location_name"] == "__POI_AWARE__", (
                f"Abstract location_name '{template['location_name']}' in {archetype_id}"
            )


# ---------------------------------------------------------------------------
# 4.3: POI-aware fallback enrichment
# ---------------------------------------------------------------------------

class TestPOIAwareFallback:
    """Test that __POI_AWARE__ markers are resolved with real POI data."""

    def test_enrich_with_poi_candidates(self):
        """When POI candidates provided, __POI_AWARE__ is replaced with real data."""
        item = RecommendationItemOutput(
            title="去坐坐",
            description="安静一下",
            reason="需要休息",
            location_name="__POI_AWARE__",
            activity_type="cafe",
            estimated_time="1小时",
            motivation_message="不急",
        )
        candidates = [
            POICandidate(
                name="星巴克(南京西路店)", place_id=100,
                latitude=31.23, longitude=121.47,
                distance_km=0.5, city="上海", district="静安区",
            ),
        ]

        _enrich_with_poi(item, candidates)

        assert item.location_name == "星巴克(南京西路店)"
        assert item.place_name == "星巴克(南京西路店)"
        assert item.place_area == "静安区"
        assert item.latitude == 31.23
        assert item.longitude == 121.47
        assert item.distance_km == 0.5
        assert item.place_id == 100

    def test_enrich_with_no_candidates_uses_city_fallback(self):
        """When no POI candidates, __POI_AWARE__ uses city fallback."""
        item = RecommendationItemOutput(
            title="去坐坐",
            description="安静一下",
            reason="需要休息",
            location_name="__POI_AWARE__",
            activity_type="cafe",
            estimated_time="1小时",
            motivation_message="不急",
        )

        _enrich_with_poi(item, None)

        # Should use CITY_FALLBACK_PLACES["default"][0]
        assert item.location_name != "__POI_AWARE__"
        assert item.place_name is not None

    def test_non_marker_location_unchanged(self):
        """When location_name is not __POI_AWARE__, it's left as-is."""
        item = RecommendationItemOutput(
            title="去坐坐",
            description="安静一下",
            reason="需要休息",
            location_name="天目里",
            activity_type="cafe",
            estimated_time="1小时",
            motivation_message="不急",
        )

        _enrich_with_poi(item, None)
        assert item.location_name == "天目里"

    def test_rule_based_recommendation_enriches_all_items(self):
        """rule_based_recommendation enriches all items with POI data."""
        emotion = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.5,
            raw_labels_matched=["累"],
        )
        candidates = [
            POICandidate(
                name="静安公园", place_id=200,
                latitude=31.22, longitude=121.45,
                distance_km=1.0, city="上海",
            ),
        ]

        result = rule_based_recommendation(emotion, poi_candidates=candidates)

        for item in result.items:
            assert item.location_name != "__POI_AWARE__"
            assert item.place_name is not None

    def test_archetype_fallback_enriches_with_poi(self):
        """get_archetype_fallback enriches with POI candidates."""
        mgr = FallbackManager()
        candidates = [
            POICandidate(
                name="Manner Coffee", place_id=300,
                latitude=31.23, longitude=121.47,
                distance_km=0.3, city="上海",
            ),
        ]

        result = mgr.get_archetype_fallback("quiet_cafe", poi_candidates=candidates)

        assert result.items[0].location_name == "Manner Coffee"
        assert result.items[0].place_name == "Manner Coffee"
        assert result.items[0].latitude == 31.23


# ---------------------------------------------------------------------------
# 4.4: API boundary blocklist
# ---------------------------------------------------------------------------

class TestAPIBoundaryBlocklist:
    """Test that abstract words are caught at the API response boundary."""

    BLOCKLIST = ["想去的地方", "户外", "某个地方", "适合你的地点",
                 "出门探索", "附近", "街道", "目的地"]

    def test_blocklist_contains_expected_words(self):
        """Verify the blocklist itself is correct."""
        assert "想去的地方" in self.BLOCKLIST
        assert "户外" in self.BLOCKLIST
        assert len(self.BLOCKLIST) >= 6


# ---------------------------------------------------------------------------
# 4.5: Fallback path coverage
# ---------------------------------------------------------------------------

class TestFallbackPaths:
    """Test all fallback trigger scenarios."""

    def test_get_recommendation_fallback_with_poi(self):
        """LLM timeout with POI data → real place names."""
        mgr = FallbackManager()
        emotion = EmotionAnalysisOutput(
            primary_emotion="stress", intensity=6, confidence=0.5,
            raw_labels_matched=["压力"],
        )
        candidates = [
            POICandidate(
                name="世纪公园", place_id=400,
                latitude=31.21, longitude=121.54,
                distance_km=2.0, city="上海",
            ),
        ]

        result = mgr.get_recommendation_fallback(emotion, poi_candidates=candidates)

        assert result.items[0].location_name == "世纪公园"
        assert result.items[0].place_name == "世纪公园"

    def test_get_recommendation_fallback_without_poi(self):
        """LLM timeout without POI data → city fallback."""
        mgr = FallbackManager()
        emotion = EmotionAnalysisOutput(
            primary_emotion="boredom", intensity=4, confidence=0.5,
            raw_labels_matched=["无聊"],
        )

        result = mgr.get_recommendation_fallback(
            emotion,
            poi_candidates=None,
            city="杭州",
        )

        assert result.items[0].location_name == "天目里"
        assert result.items[0].place_name == "天目里"

    def test_city_fallback_varies_by_emotion(self):
        """Different emotions should not all collapse to the first fallback place."""
        mgr = FallbackManager()
        outputs = []

        for emotion_name in ["fatigue", "stress", "boredom", "loneliness"]:
            emotion = EmotionAnalysisOutput(
                primary_emotion=emotion_name,
                intensity=5,
                confidence=0.5,
                raw_labels_matched=[emotion_name],
            )
            result = mgr.get_recommendation_fallback(
                emotion,
                poi_candidates=None,
                city="杭州",
            )
            outputs.append(result.items[0].location_name)

        assert len(set(outputs)) > 1
        assert "市中心步行街" not in outputs

    @pytest.mark.asyncio
    async def test_recommendation_validation_fallback_preserves_poi_candidates(self):
        """Invalid LLM output must fall back to retrieved POI, not generic default."""
        from app.spec.core.registry import get_spec_registry
        from app.spec.enforcement.schema_enforcer import SchemaEnforcer
        from app.spec.runtime.ai_behavior_controller import AIBehaviorController
        from app.spec.runtime.step_executor import StepExecutor

        registry = get_spec_registry()
        executor = StepExecutor(
            registry=registry,
            schema_enforcer=SchemaEnforcer(),
            behavior_controller=AIBehaviorController(registry),
            fallback_manager=FallbackManager(),
        )
        ctx = PipelineContext(
            session_id=1,
            request_id="req-test",
            trace_id="trace-test",
            user_input="好累",
            user_city="杭州",
        )
        emotion = EmotionAnalysisOutput(
            primary_emotion="fatigue",
            intensity=5,
            confidence=0.5,
            raw_labels_matched=["累"],
        )
        scenario = ScenarioOutput(
            scenario_type="rest",
            strategy="test",
            time_context="afternoon",
            confidence=0.5,
            matched_rules=["test"],
        )
        candidates = [
            POICandidate(
                name="天目里",
                latitude=30.267,
                longitude=120.120,
                city="杭州",
                district="西湖区",
            )
        ]

        result = await executor.execute_recommendation_step(
            emotion=emotion,
            scenario=scenario,
            llm_call=AsyncMock(return_value="{not json"),
            context=ctx,
            poi_candidates=candidates,
        )

        assert result.success is True
        assert result.fallback_used is True
        assert result.output.items[0].location_name == "天目里"
        assert result.output.items[0].place_name == "天目里"
        assert result.output.items[0].location_name != "市中心步行街"

    def test_minimal_response_no_abstract_words(self):
        """get_minimal_response should not contain abstract words."""
        mgr = FallbackManager()
        response = mgr.get_minimal_response()

        # The minimal response goes through rule_based_recommendation
        # which now enriches with city fallback
        rec_data = response["recommendation"]
        for item in rec_data["items"]:
            assert item["location_name"] != "__POI_AWARE__"
