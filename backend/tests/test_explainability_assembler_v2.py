"""Unit tests for ExplainabilityAssembler V2 (Reality Layer)."""

import pytest

from app.services.explainability_assembler_v2 import (
    ExplainabilityAssembler,
    _build_rationale_key,
)
from app.schemas.emotion_scene_rule import SceneCandidate, SceneResolutionResult


class TestBuildRationaleKey:
    def test_fatigue_to_quiet_recovery(self):
        key = _build_rationale_key("疲劳", "quiet_recovery")
        assert key == "fatigue_to_quiet_recovery"

    def test_boredom_to_gentle_walk(self):
        key = _build_rationale_key("无聊", "gentle_walk")
        assert key == "boredom_to_gentle_walk"

    def test_unknown_emotion(self):
        key = _build_rationale_key("未知", "quiet_recovery")
        assert key == "default_to_quiet_recovery"


class TestExplainabilityAssemblerV2:
    def test_build_chain_with_resolution(self):
        assembler = ExplainabilityAssembler()
        resolution = SceneResolutionResult(
            candidates=[
                SceneCandidate(
                    scene_id="quiet_recovery",
                    name_zh="安静恢复",
                    score=0.85,
                )
            ],
            input_tags=["疲劳"],
            input_confidence=0.8,
        )
        chain = assembler.build_reasoning_chain(
            emotion_tags=["疲劳"],
            emotion_intensity=7.0,
            scene_resolution=resolution,
            scene_name="安静恢复",
        )
        assert chain.scene_id == "quiet_recovery"
        assert chain.rationale_key == "fatigue_to_quiet_recovery"
        assert chain.emotion_rationale is not None
        assert "疲劳" in chain.emotion_rationale

    def test_build_chain_without_resolution(self):
        assembler = ExplainabilityAssembler()
        chain = assembler.build_reasoning_chain(
            emotion_tags=["疲劳"],
            emotion_intensity=7.0,
        )
        assert chain.scene_id is None
        assert chain.rationale_key is None

    def test_build_chain_with_place_match(self):
        from app.schemas.place_scene import PlaceMatchResult

        assembler = ExplainabilityAssembler()
        place_match = PlaceMatchResult(
            place_id=1,
            public_id="test-uuid",
            place_name="静安咖啡馆",
            scene_id="quiet_recovery",
            match_score=0.85,
            latitude=31.23,
            longitude=121.47,
        )
        chain = assembler.build_reasoning_chain(
            emotion_tags=["疲劳"],
            emotion_intensity=7.0,
            place_match=place_match,
            scene_name="安静恢复",
        )
        assert chain.scene_id == "quiet_recovery"
        assert chain.match_score == 0.85
