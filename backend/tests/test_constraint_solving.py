"""Tests for constraint solving — open hours, weather, budget filters."""

from datetime import datetime

from app.services.route_planner.candidate_retriever import (
    _parse_open_hours,
    _weather_matches,
)
from app.services.price_normalizer import price_match_score, budget_to_price_levels


class TestOpenHoursFilter:
    """Test opening hours parsing and filtering."""

    def test_open_during_hours(self):
        is_open, closing = _parse_open_hours(
            {"sat": "09:00-18:00"},
            datetime(2026, 6, 6, 14, 0),  # Saturday 14:00
        )
        assert is_open is True
        assert closing is False

    def test_closed_after_hours(self):
        is_open, _ = _parse_open_hours(
            {"sat": "09:00-18:00"},
            datetime(2026, 6, 6, 20, 0),  # Saturday 20:00
        )
        assert is_open is False

    def test_closed_before_hours(self):
        is_open, _ = _parse_open_hours(
            {"sat": "09:00-18:00"},
            datetime(2026, 6, 6, 7, 0),  # Saturday 07:00
        )
        assert is_open is False

    def test_closing_soon(self):
        is_open, closing = _parse_open_hours(
            {"sat": "09:00-18:00"},
            datetime(2026, 6, 6, 17, 40),  # Saturday 17:40 (20 min before close)
        )
        assert is_open is True
        assert closing is True

    def test_no_hours_data(self):
        is_open, closing = _parse_open_hours(None, datetime(2026, 6, 6, 14, 0))
        assert is_open is True
        assert closing is False

    def test_no_departure_time(self):
        is_open, closing = _parse_open_hours({"sat": "09:00-18:00"}, None)
        assert is_open is True
        assert closing is False

    def test_wrong_day(self):
        """No entry for the queried day → assume open."""
        is_open, _ = _parse_open_hours(
            {"mon": "09:00-18:00"},
            datetime(2026, 6, 6, 14, 0),  # Saturday, but only mon hours
        )
        assert is_open is True

    def test_multiple_days(self):
        hours = {
            "mon": "09:00-22:00",
            "tue": "09:00-22:00",
            "wed": "09:00-22:00",
            "thu": "09:00-22:00",
            "fri": "09:00-23:00",
            "sat": "10:00-23:00",
            "sun": "10:00-21:00",
        }
        # Saturday 10:30 → open
        assert _parse_open_hours(hours, datetime(2026, 6, 6, 10, 30))[0] is True
        # Sunday 22:00 → closed
        assert _parse_open_hours(hours, datetime(2026, 6, 7, 22, 0))[0] is False


class TestWeatherFilter:
    """Test weather suitability matching."""

    def test_any_weather(self):
        assert _weather_matches(["any"], "rainy") is True

    def test_matching_weather(self):
        assert _weather_matches(["sunny", "cloudy"], "sunny") is True

    def test_mismatching_weather(self):
        assert _weather_matches(["sunny", "cloudy"], "rainy") is False

    def test_no_weather_data(self):
        assert _weather_matches(None, "rainy") is True

    def test_no_current_weather(self):
        assert _weather_matches(["sunny"], None) is True

    def test_empty_suitability(self):
        assert _weather_matches([], "sunny") is True


class TestBudgetFilter:
    """Test budget-based price filtering."""

    def test_low_budget_excludes_expensive(self):
        assert price_match_score("$$$", "low") == 0.2

    def test_low_budget_accepts_cheap(self):
        assert price_match_score("$", "low") == 1.0

    def test_high_budget_prefers_expensive(self):
        assert price_match_score("$$$", "high") == 1.0

    def test_high_budget_accepts_medium(self):
        assert price_match_score("$$", "high") == 0.8

    def test_medium_budget_accepts_all(self):
        levels = budget_to_price_levels("medium")
        assert "$" in levels
        assert "$$" in levels
        assert "$$$" in levels
