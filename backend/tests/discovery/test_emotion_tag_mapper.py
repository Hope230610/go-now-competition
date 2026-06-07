"""Tests for EmotionTagMapper — rule-based mapping and fallback."""

import pytest
from pathlib import Path
from app.services.emotion_tag_mapper import EmotionTagMapper


@pytest.fixture
def mapper():
    spec_path = Path(__file__).parent.parent.parent / "app" / "spec" / "emotion_space" / "poi_emotion_mapping.yaml"
    return EmotionTagMapper(spec_path)


class TestEmotionTagMapper:
    def test_map_cafe(self, mapper):
        emotions = mapper.map_category("咖啡厅")
        assert len(emotions) == 2
        labels = [e["label"] for e in emotions]
        assert "安慰" in labels
        assert "治愈" in labels

    def test_map_park(self, mapper):
        emotions = mapper.map_category("公园")
        assert len(emotions) >= 1
        assert emotions[0]["label"] == "放松"
        assert emotions[0]["weight"] >= 0.8

    def test_map_gym(self, mapper):
        emotions = mapper.map_category("健身房")
        assert len(emotions) >= 1
        assert emotions[0]["label"] == "释放"

    def test_unmapped_category_returns_empty(self, mapper):
        emotions = mapper.map_category("未知类别XYZ")
        assert emotions == []

    def test_partial_match(self, mapper):
        # "安静咖啡厅" should match "咖啡厅" (category is substring of input)
        emotions = mapper.map_category("安静咖啡厅")
        assert len(emotions) > 0

    def test_get_archetype_fit(self, mapper):
        archetype = mapper.get_archetype_fit("咖啡厅")
        assert archetype == "quiet_cafe"

    def test_mapped_categories_list(self, mapper):
        cats = mapper.mapped_categories
        assert "咖啡厅" in cats
        assert "公园" in cats
        assert "健身房" in cats

    def test_fallback_config(self, mapper):
        assert mapper.needs_llm_fallback is True
        assert mapper.confidence_threshold == 0.7
