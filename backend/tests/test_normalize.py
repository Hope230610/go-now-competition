"""Unit tests for app/ai/normalize.py — the AI output normalize layer."""

import pytest
from app.ai.normalize import (
    normalize_emotion_analysis,
    normalize_recommendation,
    normalize_motivation_message,
    _clamp_float,
    _normalize_potential_needs,
)


# ---------------------------------------------------------------------------
# _clamp_float
# ---------------------------------------------------------------------------

def test_clamp_float_normal():
    assert _clamp_float(0.5, 0.0, 1.0) == 0.5


def test_clamp_float_above():
    assert _clamp_float(1.5, 0.0, 1.0) == 1.0


def test_clamp_float_below():
    assert _clamp_float(-0.5, 0.0, 1.0) == 0.0


def test_clamp_float_none():
    assert _clamp_float(None, 0.0, 1.0) == 0.5


def test_clamp_float_invalid():
    assert _clamp_float("abc", 0.0, 1.0) == 0.5


def test_clamp_float_string_number():
    assert _clamp_float("0.7", 0.0, 1.0) == 0.7


def test_clamp_float_negative_range():
    assert _clamp_float(0.5, -1.0, 1.0) == 0.5
    assert _clamp_float(-1.5, -1.0, 1.0) == -1.0
    assert _clamp_float(1.5, -1.0, 1.0) == 1.0


# ---------------------------------------------------------------------------
# _normalize_potential_needs
# ---------------------------------------------------------------------------

def test_needs_none():
    result = _normalize_potential_needs(None)
    assert result == {"items": [], "reasoning": ""}


def test_needs_list():
    result = _normalize_potential_needs(["rest", "company"])
    assert result["items"] == ["rest", "company"]
    assert result["reasoning"] == ""


def test_needs_dict():
    result = _normalize_potential_needs({"items": ["a"], "reasoning": "because"})
    assert result["items"] == ["a"]
    assert result["reasoning"] == "because"


def test_needs_string_item_in_dict():
    result = _normalize_potential_needs({"items": "single", "reasoning": "r"})
    assert result["items"] == ["single"]


def test_needs_string_value():
    result = _normalize_potential_needs("just a string")
    assert result["items"] == ["just a string"]


def test_needs_empty_dict():
    result = _normalize_potential_needs({})
    assert result == {"items": [], "reasoning": ""}
