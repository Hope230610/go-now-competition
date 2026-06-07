"""Tests for Price Normalizer."""

from app.services.price_normalizer import (
    normalize_price,
    budget_to_price_levels,
    price_match_score,
)


class TestNormalizePrice:
    """Test cost → price level mapping."""

    def test_low_cost(self):
        assert normalize_price(30) == "$"

    def test_mid_cost(self):
        assert normalize_price(88) == "$$"

    def test_high_cost(self):
        assert normalize_price(200) == "$$$"

    def test_boundary_50(self):
        assert normalize_price(50) == "$"
        assert normalize_price(51) == "$$"

    def test_boundary_150(self):
        assert normalize_price(150) == "$$"
        assert normalize_price(151) == "$$$"

    def test_none(self):
        assert normalize_price(None) is None

    def test_zero(self):
        assert normalize_price(0) == "$"


class TestBudgetToPriceLevels:
    """Test budget → acceptable price levels mapping."""

    def test_low_budget(self):
        assert budget_to_price_levels("low") == {"$", "$$"}

    def test_medium_budget(self):
        assert budget_to_price_levels("medium") == {"$", "$$", "$$$"}

    def test_high_budget(self):
        assert budget_to_price_levels("high") == {"$$", "$$$"}

    def test_unknown_budget(self):
        assert budget_to_price_levels("unknown") is None


class TestPriceMatchScore:
    """Test price-match scoring."""

    def test_perfect_match_low(self):
        assert price_match_score("$", "low") == 1.0

    def test_perfect_match_high(self):
        assert price_match_score("$$$", "high") == 1.0

    def test_acceptable_match(self):
        assert price_match_score("$$", "low") == 0.8

    def test_mismatch(self):
        assert price_match_score("$$$", "low") == 0.2

    def test_unknown_price(self):
        assert price_match_score(None, "low") == 0.5
