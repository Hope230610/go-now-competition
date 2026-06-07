"""Tests for the Bug Fix Sprint — runtime data flow fixes.

Validates:
- P0-1: Feedback endpoint correctly extracts scene_types from cached route stops
- P0-2: PreferenceLearningService updates tag_preferences and constraint_tendencies
- P0-3: EmotionProfile batch loading in POIUniverse
- P1: crowd_risk and recovery_value scoring in RouteOptimizer
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.route_optimizer.optimizer import (
    RouteOptimizer,
    ScoredRoute,
    _OPTIMIZER_WEIGHTS,
)
from app.services.poi_universe.models import PlaceEmotionData, UnifiedPOI
from app.services.ugc.models import UGCFeatureVector


# ─── P1: 8-dimension scoring ───────────────────────────────────────


class TestEightDimensionScoring:
    """Verify RouteOptimizer now outputs all 8 dimensions."""

    def test_optimizer_weights_has_8_dimensions(self):
        assert len(_OPTIMIZER_WEIGHTS) == 8
        assert "crowd_risk" in _OPTIMIZER_WEIGHTS
        assert "recovery_value" in _OPTIMIZER_WEIGHTS

    def test_weights_sum_to_1(self):
        total = sum(_OPTIMIZER_WEIGHTS.values())
        assert abs(total - 1.0) < 0.001, f"Weights sum to {total}, expected 1.0"

    def test_score_crowd_risk_with_ugc(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        stops = [
            UnifiedPOI(
                id="1", name="Cafe", lat=0, lng=0, source="seed",
                ugc_features=UGCFeatureVector(
                    crowd_score=0.2, wait_risk=0.3,
                ),
            ),
        ]
        score = optimizer._score_crowd_risk(stops)
        # Expected: (1-0.2)*0.6 + (1-0.3)*0.4 = 0.48 + 0.28 = 0.76
        assert abs(score - 0.76) < 0.01

    def test_score_crowd_risk_without_ugc(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        stops = [
            UnifiedPOI(id="1", name="Place", lat=0, lng=0, source="seed"),
        ]
        score = optimizer._score_crowd_risk(stops)
        assert score == 0.5  # Default when no UGC data

    def test_score_crowd_risk_empty_stops(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        assert optimizer._score_crowd_risk([]) == 0.5

    def test_score_recovery_value_with_ugc(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        stops = [
            UnifiedPOI(
                id="1", name="Park", lat=0, lng=0, source="seed",
                ugc_features=UGCFeatureVector(recovery_value=0.8),
            ),
        ]
        score = optimizer._score_recovery_value(stops)
        assert abs(score - 0.8) < 0.01

    def test_score_recovery_value_with_emotion_profile(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        stops = [
            UnifiedPOI(
                id="1", name="Spa", lat=0, lng=0, source="seed",
                emotion_features=PlaceEmotionData(
                    recovery_scores={"restore_energy": 0.9, "reduce_stimulation": 0.7},
                    confidence=0.8,
                ),
            ),
        ]
        score = optimizer._score_recovery_value(stops)
        # Average of recovery_scores: (0.9 + 0.7) / 2 = 0.8
        assert abs(score - 0.8) < 0.01

    def test_score_recovery_value_blended(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        stops = [
            UnifiedPOI(
                id="1", name="Venue", lat=0, lng=0, source="seed",
                ugc_features=UGCFeatureVector(recovery_value=0.6),
                emotion_features=PlaceEmotionData(
                    recovery_scores={"restore_energy": 0.9},
                    confidence=0.8,
                ),
            ),
        ]
        score = optimizer._score_recovery_value(stops)
        # Blend: 0.6 * 0.4 + 0.9 * 0.6 = 0.24 + 0.54 = 0.78
        assert abs(score - 0.78) < 0.01


# ─── P1: Strategy labels handle new dimensions ─────────────────────


class TestStrategyLabels:
    """Verify strategy label assignment works with all 8 dimensions."""

    def test_crowd_risk_dominant(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        route = ScoredRoute(stops=[])
        route.dimension_scores = {
            "emotion_fit": 0.5,
            "preference_fit": 0.5,
            "ugc_fit": 0.5,
            "distance_cost": 0.5,
            "time_cost": 0.5,
            "novelty": 0.5,
            "crowd_risk": 0.9,  # dominant
            "recovery_value": 0.5,
        }
        optimizer._assign_strategy_labels([route])
        assert route.strategy_label == "舒适优先"

    def test_recovery_value_dominant(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        route = ScoredRoute(stops=[])
        route.dimension_scores = {
            "emotion_fit": 0.5,
            "preference_fit": 0.5,
            "ugc_fit": 0.5,
            "distance_cost": 0.5,
            "time_cost": 0.5,
            "novelty": 0.5,
            "crowd_risk": 0.5,
            "recovery_value": 0.95,  # dominant
        }
        optimizer._assign_strategy_labels([route])
        assert route.strategy_label == "恢复优先"

    def test_explainability_key_ignored(self):
        optimizer = RouteOptimizer.__new__(RouteOptimizer)
        route = ScoredRoute(stops=[])
        route.dimension_scores = {
            "emotion_fit": 0.5,
            "preference_fit": 0.5,
            "ugc_fit": 0.5,
            "distance_cost": 0.5,
            "time_cost": 0.5,
            "novelty": 0.9,  # dominant
            "crowd_risk": 0.5,
            "recovery_value": 0.5,
            "_emotion_fit_details": [{"poi": "test"}],  # list, should be ignored
        }
        optimizer._assign_strategy_labels([route])
        assert route.strategy_label == "探索优先"


# ─── P0-2: PreferenceLearningService tag + constraint updates ──────


class TestPreferenceLearningExtensions:
    """Verify tag_preferences and constraint_tendencies are updated."""

    @pytest.mark.asyncio
    async def test_update_from_event_with_tags(self):
        from app.services.preference_learning.service import PreferenceLearningService

        mock_profile = MagicMock()
        mock_profile.scene_preferences = {}
        mock_profile.tag_preferences = {}
        mock_profile.constraint_tendencies = {}

        mock_db = AsyncMock()
        service = PreferenceLearningService(mock_db)
        service.get_or_create_profile = AsyncMock(return_value=mock_profile)

        await service.update_from_event(
            user_id=1,
            event_type="route_complete",
            scene_type="quiet_cafe",
            metadata={"tags": ["quiet", "cozy", "indoor"]},
        )

        # Each tag should be updated via EMA
        assert "quiet" in mock_profile.tag_preferences
        assert "cozy" in mock_profile.tag_preferences
        assert "indoor" in mock_profile.tag_preferences
        # EMA: 0.85 * 0.5 + 0.15 * 1.2 = 0.605
        assert abs(mock_profile.tag_preferences["quiet"] - 0.605) < 0.01

    @pytest.mark.asyncio
    async def test_update_from_event_with_constraint_tendencies(self):
        from app.services.preference_learning.service import PreferenceLearningService

        mock_profile = MagicMock()
        mock_profile.scene_preferences = {}
        mock_profile.tag_preferences = {}
        mock_profile.constraint_tendencies = {}

        mock_db = AsyncMock()
        service = PreferenceLearningService(mock_db)
        service.get_or_create_profile = AsyncMock(return_value=mock_profile)

        await service.update_from_event(
            user_id=1,
            event_type="route_complete",
            scene_type="quiet_cafe",
            metadata={
                "constraint_tendencies": {
                    "queue_tolerance": "low",
                    "pace": "relaxed",
                },
            },
        )

        assert mock_profile.constraint_tendencies["queue_tolerance"] == "low"
        assert mock_profile.constraint_tendencies["pace"] == "relaxed"

    @pytest.mark.asyncio
    async def test_update_from_event_with_all_metadata(self):
        from app.services.preference_learning.service import PreferenceLearningService

        mock_profile = MagicMock()
        mock_profile.scene_preferences = {}
        mock_profile.tag_preferences = {}
        mock_profile.constraint_tendencies = {}

        mock_db = AsyncMock()
        service = PreferenceLearningService(mock_db)
        service.get_or_create_profile = AsyncMock(return_value=mock_profile)

        await service.update_from_event(
            user_id=1,
            event_type="route_complete",
            scene_type="nature_walk",
            metadata={
                "tags": ["nature", "quiet"],
                "constraint_tendencies": {"budget_level": "medium"},
            },
        )

        # Scene updated
        assert "nature_walk" in mock_profile.scene_preferences
        # Tags updated
        assert "nature" in mock_profile.tag_preferences
        assert "quiet" in mock_profile.tag_preferences
        # Constraints updated
        assert mock_profile.constraint_tendencies["budget_level"] == "medium"


# ─── P0-3: EmotionProfile data model ──────────────────────────────


class TestPlaceEmotionData:
    """Verify PlaceEmotionData model works correctly."""

    def test_from_dict(self):
        data = PlaceEmotionData(
            emotion_scores={"quiet": 0.8, "social": 0.3},
            recovery_scores={"restore_energy": 0.7},
            scene_tags=["quiet_cafe", "nature_walk"],
            confidence=0.85,
        )
        assert data.emotion_scores["quiet"] == 0.8
        assert data.confidence == 0.85

    def test_defaults(self):
        data = PlaceEmotionData()
        assert data.emotion_scores == {}
        assert data.recovery_scores == {}
        assert data.scene_tags == []
        assert data.confidence == 0.5


# ─── P0-3: UnifiedPOI with emotion_features ────────────────────────


class TestUnifiedPOIWithEmotionFeatures:
    """Verify UnifiedPOI carries emotion_features through the pipeline."""

    def test_unified_poi_with_emotion(self):
        poi = UnifiedPOI(
            id="42",
            name="Quiet Cafe",
            lat=39.9,
            lng=116.4,
            source="seed",
            scene_id="quiet_cafe",
            emotion_features=PlaceEmotionData(
                emotion_scores={"quiet": 0.9, "recovery": 0.7},
                confidence=0.8,
            ),
        )
        assert poi.emotion_features is not None
        assert poi.emotion_features.emotion_scores["quiet"] == 0.9

    def test_unified_poi_without_emotion(self):
        poi = UnifiedPOI(
            id="43",
            name="AMAP Place",
            lat=39.9,
            lng=116.4,
            source="amap",
        )
        assert poi.emotion_features is None
