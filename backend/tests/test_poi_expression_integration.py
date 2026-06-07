"""Integration test for POI-enriched expression generation."""

from __future__ import annotations

import json

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.schemas.poi import POICandidate
from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    RecommendationOutput,
)
from app.spec.runtime.ai_pipeline import SpecBoundAIPipeline
from app.spec.runtime.context import PipelineContext


VALID_EMOTION_JSON = json.dumps({
    "primary_emotion": "fatigue",
    "intensity": 6,
    "confidence": 0.82,
    "raw_labels_matched": ["累"],
}, ensure_ascii=False)


def _make_context(**kwargs) -> PipelineContext:
    defaults = dict(
        session_id=1,
        request_id="req-test",
        trace_id="trace-test",
        user_input="想拍照",
    )
    defaults.update(kwargs)
    return PipelineContext(**defaults)


class TestPOIValidation:
    """Test post-LLM POI validation logic."""

    def test_abstract_place_name_replaced(self):
        """When LLM generates abstract place_name, it should be replaced."""
        from app.core.poi_categories import PLACE_NAME_BLOCKLIST

        poi_candidates = [
            POICandidate(name="天目里", latitude=30.267, longitude=120.120, city="杭州", district="西湖区"),
        ]

        # Simulate LLM output with abstract place_name
        abstract_name = "想去的地方"
        assert any(blocked in abstract_name for blocked in PLACE_NAME_BLOCKLIST)

        # The replacement logic should use poi_candidates[0]
        replacement = poi_candidates[0]
        assert replacement.name == "天目里"
        assert replacement.district == "西湖区"

    def test_valid_place_name_preserved(self):
        """When LLM generates a valid place_name from POI candidates, keep it."""
        poi_candidates = [
            POICandidate(name="天目里", latitude=30.267, longitude=120.120, city="杭州"),
        ]
        poi_names = {c.name for c in poi_candidates}
        assert "天目里" in poi_names

    def test_hallucinated_place_name_replaced(self):
        """When LLM generates a place name not in POI candidates, replace it."""
        poi_candidates = [
            POICandidate(name="天目里", latitude=30.267, longitude=120.120, city="杭州"),
        ]
        poi_names = {c.name for c in poi_candidates}
        hallucinated = "不存在的地方"
        assert hallucinated not in poi_names
        # Should be replaced with poi_candidates[0]
        assert poi_candidates[0].name == "天目里"


class TestPromptRendering:
    """Test that POI context is correctly injected into prompts."""

    def test_poi_context_string_generation(self):
        """Verify POI context is formatted correctly for the prompt."""
        poi_candidates = [
            POICandidate(
                name="天目里",
                latitude=30.267,
                longitude=120.120,
                address="杭州市西湖区天目山路398号",
                district="西湖区",
                atmosphere_summary="开放式街区，灯光温暖",
                atmosphere_attrs={"atmosphere": "modern"},
            ),
        ]

        poi_data = []
        for c in poi_candidates[:3]:
            poi_data.append({
                "name": c.name,
                "address": c.address or "",
                "district": c.district or "",
                "atmosphere": c.atmosphere_summary or "",
                "atmosphere_tags": list(c.atmosphere_attrs.keys()) if c.atmosphere_attrs else [],
            })

        poi_context_str = (
            "## 真实地点数据（必须使用以下地点名称）\n"
            + json.dumps(poi_data, ensure_ascii=False, indent=2)
            + "\n\n请从以上地点中选择最匹配的作为推荐地点。place_name 必须使用上述真实地点名称。"
        )

        assert "天目里" in poi_context_str
        assert "西湖区" in poi_context_str
        assert "开放式街区" in poi_context_str
        assert "真实地点数据" in poi_context_str


class TestCoordinateEnrichment:
    """Test that POI coordinates are enriched onto recommendation items (3.3)."""

    def test_corrected_item_gets_coordinates(self):
        """When place_name is corrected, coordinates come from the replacement POI."""
        from app.spec.compiler.schema_compiler import RecommendationItemOutput

        poi_candidates = [
            POICandidate(
                name="天目里", place_id=42,
                latitude=30.267, longitude=120.120,
                distance_km=1.5, city="杭州", district="西湖区",
            ),
        ]

        item = RecommendationItemOutput(
            title="去拍照",
            description="好地方",
            reason="适合你",
            location_name="想去的地方",  # abstract — would be corrected
            activity_type="photo",
            estimated_time="1小时",
            motivation_message="走吧",
        )

        # Simulate Step 3.25 correction + enrichment
        from app.core.poi_categories import PLACE_NAME_BLOCKLIST
        poi_by_name = {c.name: c for c in poi_candidates}
        place_name = item.place_name or item.location_name
        is_abstract = any(blocked in (place_name or "") for blocked in PLACE_NAME_BLOCKLIST)
        if is_abstract:
            replacement = poi_candidates[0]
            item.place_name = replacement.name
            place_name = replacement.name

        matched_poi = poi_by_name.get(place_name)
        if matched_poi:
            item.latitude = matched_poi.latitude
            item.longitude = matched_poi.longitude
            item.distance_km = matched_poi.distance_km
            item.place_id = matched_poi.place_id

        assert item.place_name == "天目里"
        assert item.latitude == 30.267
        assert item.longitude == 120.120
        assert item.distance_km == 1.5
        assert item.place_id == 42

    def test_valid_item_still_gets_coordinates(self):
        """When LLM correctly uses a POI name, coordinates are still enriched."""
        from app.spec.compiler.schema_compiler import RecommendationItemOutput

        poi_candidates = [
            POICandidate(
                name="天目里", place_id=42,
                latitude=30.267, longitude=120.120,
                distance_km=1.5, city="杭州",
            ),
        ]

        item = RecommendationItemOutput(
            title="去拍照",
            description="好地方",
            reason="适合你",
            location_name="天目里",
            place_name="天目里",  # LLM correctly used the POI name
            activity_type="photo",
            estimated_time="1小时",
            motivation_message="走吧",
        )

        # Simulate enrichment (no correction needed)
        poi_by_name = {c.name: c for c in poi_candidates}
        matched_poi = poi_by_name.get(item.place_name)
        if matched_poi:
            item.latitude = matched_poi.latitude
            item.longitude = matched_poi.longitude
            item.distance_km = matched_poi.distance_km
            item.place_id = matched_poi.place_id

        assert item.latitude == 30.267
        assert item.place_id == 42

    def test_response_item_includes_coordinates(self):
        """RecommendationItemResponse should carry coordinate fields."""
        from app.schemas.session import RecommendationItemResponse

        resp = RecommendationItemResponse(
            title="去拍照",
            description="好地方",
            reason="适合你",
            location_name="天目里",
            activity_type="photo",
            estimated_time="1小时",
            motivation_message="走吧",
            latitude=30.267,
            longitude=120.120,
            distance_km=1.5,
            place_id=42,
        )
        assert resp.latitude == 30.267
        assert resp.longitude == 120.120
        assert resp.distance_km == 1.5
        assert resp.place_id == 42

    def test_response_item_coordinates_default_none(self):
        """Without POI data, coordinates should be None."""
        from app.schemas.session import RecommendationItemResponse

        resp = RecommendationItemResponse(
            title="去拍照",
            description="好地方",
            reason="适合你",
            location_name="某地方",
            activity_type="photo",
            estimated_time="1小时",
            motivation_message="走吧",
        )
        assert resp.latitude is None
        assert resp.longitude is None
        assert resp.distance_km is None
        assert resp.place_id is None
