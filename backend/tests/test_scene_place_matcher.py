"""Unit tests for ScenePlaceMatcher atmosphere_fit computation."""

import pytest

from app.services.scene_place_matcher import _compute_atmosphere_fit


class TestAtmosphereFit:
    def test_perfect_match(self):
        place_attrs = {"atmosphere": "quiet", "crowd_level": "low"}
        scene_reqs = {
            "atmosphere": ["quiet", "serene", "cozy"],
            "crowd_level": ["empty", "low"],
        }
        fit = _compute_atmosphere_fit(place_attrs, scene_reqs)
        assert fit == 1.0

    def test_partial_match(self):
        place_attrs = {"atmosphere": "quiet", "crowd_level": "busy"}
        scene_reqs = {
            "atmosphere": ["quiet", "serene"],
            "crowd_level": ["empty", "low"],
        }
        fit = _compute_atmosphere_fit(place_attrs, scene_reqs)
        assert fit == 0.5

    def test_no_match(self):
        place_attrs = {"atmosphere": "energetic", "crowd_level": "packed"}
        scene_reqs = {
            "atmosphere": ["quiet", "serene"],
            "crowd_level": ["empty", "low"],
        }
        fit = _compute_atmosphere_fit(place_attrs, scene_reqs)
        assert fit == 0.0

    def test_no_place_attrs(self):
        fit = _compute_atmosphere_fit(None, {"atmosphere": ["quiet"]})
        assert fit == 0.5

    def test_no_scene_requirements(self):
        fit = _compute_atmosphere_fit({"atmosphere": "quiet"}, {})
        assert fit == 0.5
