"""Tests for EmotionRouteGraph — emotion → goal → scene → poi_tag graph."""

import pytest

from app.domain.emotion_graph.graph import (
    EmotionRouteGraph,
    GraphQueryResult,
    SceneNode,
    get_emotion_route_graph,
)
from app.services.route_planner.recovery_goal import RecoveryGoal


class TestEmotionRouteGraphQuery:
    def setup_method(self):
        self.graph = EmotionRouteGraph()

    def test_stress_returns_release_pressure(self):
        result = self.graph.query_graph("stress")
        assert result.primary_goal == RecoveryGoal.RELEASE_PRESSURE
        assert result.confidence >= 0.8

    def test_fatigue_returns_restore_energy(self):
        result = self.graph.query_graph("fatigue")
        assert result.primary_goal == RecoveryGoal.RESTORE_ENERGY
        assert result.confidence >= 0.8

    def test_boredom_returns_seek_novelty(self):
        result = self.graph.query_graph("boredom")
        assert result.primary_goal == RecoveryGoal.SEEK_NOVELTY

    def test_anxiety_returns_reduce_stimulation(self):
        result = self.graph.query_graph("anxiety")
        assert result.primary_goal == RecoveryGoal.REDUCE_STIMULATION

    def test_loneliness_returns_light_social(self):
        result = self.graph.query_graph("loneliness")
        assert result.primary_goal == RecoveryGoal.LIGHT_SOCIAL

    def test_unknown_emotion_returns_fallback(self):
        result = self.graph.query_graph("some_weird_emotion")
        assert result.primary_goal == RecoveryGoal.RESTORE_ENERGY
        assert result.confidence <= 0.5

    def test_case_insensitive(self):
        r1 = self.graph.query_graph("STRESS")
        r2 = self.graph.query_graph("stress")
        assert r1.primary_goal == r2.primary_goal

    def test_whitespace_handling(self):
        r1 = self.graph.query_graph("  fatigue  ")
        r2 = self.graph.query_graph("fatigue")
        assert r1.primary_goal == r2.primary_goal


class TestGraphQueryResultStructure:
    def setup_method(self):
        self.graph = EmotionRouteGraph()

    def test_result_has_scene_nodes(self):
        result = self.graph.query_graph("stress")
        assert len(result.scene_nodes) >= 2

    def test_scene_nodes_have_poi_tags(self):
        result = self.graph.query_graph("stress")
        for node in result.scene_nodes:
            assert len(node.poi_tags) >= 1

    def test_scene_nodes_sorted_by_affinity(self):
        result = self.graph.query_graph("stress")
        affinities = [n.affinity for n in result.scene_nodes]
        assert affinities == sorted(affinities, reverse=True)

    def test_scene_nodes_above_min_affinity(self):
        result = self.graph.query_graph("stress")
        for node in result.scene_nodes:
            assert node.affinity >= 0.35

    def test_result_has_poi_tags(self):
        result = self.graph.query_graph("stress")
        assert len(result.poi_tags) >= 2

    def test_secondary_goals_exclude_primary(self):
        result = self.graph.query_graph("stress")
        assert result.primary_goal not in result.secondary_goals
        assert len(result.secondary_goals) == 4  # 5 total - 1 primary

    def test_stress_scenes_include_nature(self):
        result = self.graph.query_graph("stress")
        scene_types = [n.scene_type for n in result.scene_nodes]
        assert "nature_trail" in scene_types

    def test_fatigue_scenes_include_quiet(self):
        result = self.graph.query_graph("fatigue")
        scene_types = [n.scene_type for n in result.scene_nodes]
        assert "quiet_cafe" in scene_types


class TestGraphSingleton:
    def test_singleton_returns_same_instance(self):
        g1 = get_emotion_route_graph()
        g2 = get_emotion_route_graph()
        assert g1 is g2

    def test_singleton_works(self):
        graph = get_emotion_route_graph()
        result = graph.query_graph("stress")
        assert result.primary_goal == RecoveryGoal.RELEASE_PRESSURE


class TestGetSceneTags:
    def setup_method(self):
        self.graph = EmotionRouteGraph()

    def test_known_scene_type(self):
        tags = self.graph.get_scene_tags("quiet_cafe")
        assert "quiet" in tags
        assert "indoor" in tags

    def test_unknown_scene_type_returns_fallback(self):
        tags = self.graph.get_scene_tags("unknown_scene")
        assert tags == ("quiet", "low_crowd", "indoor")
