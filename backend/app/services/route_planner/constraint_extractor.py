"""ConstraintExtractor — parses user text into structured constraints.

Uses keyword matching (no LLM) for MVP. Falls back to sensible defaults.
"""

from __future__ import annotations

import re

from app.schemas.route import (
    ConstraintSet,
    FoodPreference,
    PacePreference,
    QueueTolerance,
)


# ---------------------------------------------------------------------------
# Keyword patterns → constraint values
# ---------------------------------------------------------------------------

_TIME_PATTERNS = [
    (re.compile(r"(\d+)\s*小时"), lambda m: int(m.group(1)) * 60),
    (re.compile(r"(\d+)\s*个?半?小时"), lambda m: int(m.group(1)) * 60),
    (re.compile(r"(\d+)\s*分钟"), lambda m: int(m.group(1))),
    (re.compile(r"半天"), lambda m: 240),
    (re.compile(r"一?下午"), lambda m: 180),
    (re.compile(r"放空|放松|慢慢"), lambda m: 240),
]

_QUEUE_NONE_KW = {"不想排队", "不要排队", "少排队", "避免排队", "没耐心"}
_QUEUE_LOW_KW = {"人少", "安静", "清静"}

_WALK_SLOW_KW = {"少走路", "不想走太多", "不想走", "少走", "步行少"}
_WALK_FAST_KW = {"多走走", "多走路", "步行多"}

_FOOD_PREMIUM_KW = {"吃点好的", "好吃的", "精致", "高级", "大餐"}
_FOOD_GOOD_KW = {"吃点东西", "美食", "好吃", "觅食", "吃吃"}

_PACE_SLOW_KW = {"放空", "放松", "慢慢", "不着急", "悠闲"}


def extract_constraints(user_text: str | None) -> ConstraintSet:
    """Extract structured constraints from user text.

    Falls back to defaults when text is None or patterns don't match.
    """
    if not user_text:
        return ConstraintSet()

    text = user_text.strip()
    time_budget = _extract_time_budget(text)
    queue_tolerance = _extract_queue_tolerance(text)
    pace = _extract_pace(text)
    food_preference = _extract_food_preference(text)
    max_walking = _extract_walking_distance(text, pace)

    return ConstraintSet(
        time_budget_minutes=time_budget,
        max_walking_distance_meters=max_walking,
        queue_tolerance=queue_tolerance,
        food_preference=food_preference,
        pace=pace,
    )


def _extract_time_budget(text: str) -> int:
    for pattern, extractor in _TIME_PATTERNS:
        m = pattern.search(text)
        if m:
            return max(30, min(480, extractor(m)))
    return 120  # default 2 hours


def _extract_queue_tolerance(text: str) -> QueueTolerance:
    if any(kw in text for kw in _QUEUE_NONE_KW):
        return QueueTolerance.NONE
    if any(kw in text for kw in _QUEUE_LOW_KW):
        return QueueTolerance.LOW
    return QueueTolerance.MODERATE


def _extract_pace(text: str) -> PacePreference:
    if any(kw in text for kw in _PACE_SLOW_KW):
        return PacePreference.SLOW
    return PacePreference.NORMAL


def _extract_food_preference(text: str) -> FoodPreference:
    if any(kw in text for kw in _FOOD_PREMIUM_KW):
        return FoodPreference.PREMIUM
    if any(kw in text for kw in _FOOD_GOOD_KW):
        return FoodPreference.GOOD
    return FoodPreference.ANY


def _extract_walking_distance(text: str, pace: PacePreference) -> int:
    if any(kw in text for kw in _WALK_SLOW_KW):
        return 1000
    if any(kw in text for kw in _WALK_FAST_KW):
        return 5000
    if pace == PacePreference.SLOW:
        return 1500
    return 3000
