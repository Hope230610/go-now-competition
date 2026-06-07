"""Contract tests for frozen API contracts — immutability and construction."""

from __future__ import annotations

import pytest

from app.spec.contracts.emotion_analysis import EmotionAnalysisContract
from app.spec.contracts.recommendation import (
    RecommendationContract,
    RecommendationItemContract,
)
from app.spec.contracts.pipeline_result import PipelineResultContract


class TestEmotionAnalysisContract:
    """Tests for frozen EmotionAnalysisContract."""

    def test_construction(self):
        contract = EmotionAnalysisContract(
            primary_emotion="fatigue",
            secondary_emotion="stress",
            intensity=5,
            confidence=0.8,
            raw_labels_matched=("tired", "exhausted"),
            schema_version="v1",
        )
        assert contract.primary_emotion == "fatigue"
        assert contract.secondary_emotion == "stress"
        assert contract.intensity == 5
        assert contract.confidence == 0.8
        assert contract.raw_labels_matched == ("tired", "exhausted")
        assert contract.schema_version == "v1"

    def test_none_secondary(self):
        contract = EmotionAnalysisContract(
            primary_emotion="boredom",
            secondary_emotion=None,
            intensity=3,
            confidence=0.6,
            raw_labels_matched=("bored",),
            schema_version="v1",
        )
        assert contract.secondary_emotion is None

    def test_immutability(self):
        contract = EmotionAnalysisContract(
            primary_emotion="fatigue",
            secondary_emotion=None,
            intensity=5,
            confidence=0.8,
            raw_labels_matched=("tired",),
            schema_version="v1",
        )
        with pytest.raises(AttributeError):
            contract.primary_emotion = "stress"  # type: ignore[misc]

    def test_immutability_intensity(self):
        contract = EmotionAnalysisContract(
            primary_emotion="fatigue",
            secondary_emotion=None,
            intensity=5,
            confidence=0.8,
            raw_labels_matched=("tired",),
            schema_version="v1",
        )
        with pytest.raises(AttributeError):
            contract.intensity = 8  # type: ignore[misc]


class TestRecommendationItemContract:
    """Tests for frozen RecommendationItemContract."""

    def test_construction(self):
        item = RecommendationItemContract(
            title="Nearby cafe",
            description="A quiet place",
            reason="Need rest",
            location_name="Cafe",
            activity_type="coffee",
            estimated_time="1-2小时",
            motivation_message="Take a break",
        )
        assert item.title == "Nearby cafe"
        assert item.activity_type == "coffee"

    def test_immutability(self):
        item = RecommendationItemContract(
            title="Cafe",
            description="Quiet",
            reason="Rest",
            location_name="Cafe",
            activity_type="coffee",
            estimated_time="1小时",
            motivation_message="Relax",
        )
        with pytest.raises(AttributeError):
            item.title = "New title"  # type: ignore[misc]


class TestRecommendationContract:
    """Tests for frozen RecommendationContract."""

    def test_construction(self):
        item = RecommendationItemContract(
            title="Cafe",
            description="Quiet",
            reason="Rest",
            location_name="Cafe",
            activity_type="coffee",
            estimated_time="1小时",
            motivation_message="Relax",
        )
        contract = RecommendationContract(
            items=(item,),
            schema_version="v1",
        )
        assert len(contract.items) == 1
        assert contract.items[0].title == "Cafe"

    def test_immutability(self):
        item = RecommendationItemContract(
            title="Cafe",
            description="Quiet",
            reason="Rest",
            location_name="Cafe",
            activity_type="coffee",
            estimated_time="1小时",
            motivation_message="Relax",
        )
        contract = RecommendationContract(items=(item,), schema_version="v1")
        with pytest.raises(AttributeError):
            contract.items = ()  # type: ignore[misc]


class TestPipelineResultContract:
    """Tests for frozen PipelineResultContract."""

    def test_construction(self):
        emotion = EmotionAnalysisContract(
            primary_emotion="fatigue",
            secondary_emotion=None,
            intensity=5,
            confidence=0.8,
            raw_labels_matched=("tired",),
            schema_version="v1",
        )
        item = RecommendationItemContract(
            title="Cafe",
            description="Quiet",
            reason="Rest",
            location_name="Cafe",
            activity_type="coffee",
            estimated_time="1小时",
            motivation_message="Relax",
        )
        contract = PipelineResultContract(
            emotion_analysis=emotion,
            scenario_type="rest",
            strategy="rest strategy",
            time_context="afternoon",
            scenario_confidence=0.7,
            matched_rules=("fatigue->rest",),
            recommendations=(item,),
            motivation_message="Take a walk",
            spec_version="v1",
            runtime_version="0.2.0",
        )
        assert contract.emotion_analysis.primary_emotion == "fatigue"
        assert contract.scenario_type == "rest"
        assert contract.spec_version == "v1"
        assert contract.runtime_version == "0.2.0"

    def test_immutability(self):
        emotion = EmotionAnalysisContract(
            primary_emotion="fatigue",
            secondary_emotion=None,
            intensity=5,
            confidence=0.8,
            raw_labels_matched=("tired",),
            schema_version="v1",
        )
        contract = PipelineResultContract(
            emotion_analysis=emotion,
            scenario_type="rest",
            strategy="strategy",
            time_context="afternoon",
            scenario_confidence=0.7,
            matched_rules=("rule",),
            recommendations=(),
            motivation_message="msg",
            spec_version="v1",
            runtime_version="0.2.0",
        )
        with pytest.raises(AttributeError):
            contract.spec_version = "v2"  # type: ignore[misc]

    def test_all_contracts_importable(self):
        """Verify all contracts can be imported from the package."""
        from app.spec.contracts import (
            EmotionAnalysisContract,
            PipelineResultContract,
            RecommendationContract,
            RecommendationItemContract,
        )
        assert EmotionAnalysisContract is not None
        assert RecommendationItemContract is not None
        assert RecommendationContract is not None
        assert PipelineResultContract is not None
