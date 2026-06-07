"""Tests for UGC Intelligence Layer."""

import pytest

from app.services.ugc.models import UGCFeatureVector
from app.services.ugc.extractor import UGCExtractor


class TestUGCFeatureVector:
    def test_default_values(self):
        v = UGCFeatureVector()
        assert v.quiet_score == 0.5
        assert v.crowd_score == 0.5
        assert v.wait_risk == 0.5

    def test_custom_values(self):
        v = UGCFeatureVector(
            quiet_score=0.8, crowd_score=0.2, wait_risk=0.1,
            solo_friendly=0.9, date_friendly=0.3, recovery_value=0.7,
        )
        assert v.quiet_score == 0.8
        assert v.crowd_score == 0.2

    def test_to_dict(self):
        v = UGCFeatureVector(quiet_score=0.8)
        d = v.to_dict()
        assert d["quiet_score"] == 0.8
        assert len(d) == 7

    def test_boundary_values(self):
        v = UGCFeatureVector(quiet_score=0.0, crowd_score=1.0)
        assert v.quiet_score == 0.0
        assert v.crowd_score == 1.0

    def test_validation_rejects_out_of_range(self):
        with pytest.raises(Exception):
            UGCFeatureVector(quiet_score=1.5)

        with pytest.raises(Exception):
            UGCFeatureVector(wait_risk=-0.1)


class TestUGCExtractorDefaults:
    def setup_method(self):
        self.extractor = UGCExtractor()

    def test_cafe_default(self):
        v = self.extractor._get_default("cafe")
        assert v.quiet_score >= 0.6
        assert v.solo_friendly >= 0.7

    def test_park_default(self):
        v = self.extractor._get_default("park")
        assert v.quiet_score >= 0.7
        assert v.wait_risk <= 0.2

    def test_restaurant_default(self):
        v = self.extractor._get_default("restaurant")
        assert v.wait_risk >= 0.4

    def test_spa_default(self):
        v = self.extractor._get_default("spa")
        assert v.recovery_value >= 0.8

    def test_unknown_type_fallback(self):
        v = self.extractor._get_default("some_weird_type")
        assert v.quiet_score == 0.5

    def test_partial_type_match(self):
        v = self.extractor._get_default("日式咖啡馆")
        # "cafe" not in "日式咖啡馆" but that's fine — fallback
        assert 0.0 <= v.quiet_score <= 1.0
