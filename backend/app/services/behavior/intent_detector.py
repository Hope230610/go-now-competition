"""Intent Detector V2 — Rule-based action intent detection with confidence.

Pure rules, zero LLM calls. Negative patterns (STAY) are checked first
to avoid false positives on inputs like "不想出去走走".

V2: Returns IntentSignal with confidence and ambivalence.
V1: detect_action_intent() preserved for backward compatibility.
"""

from __future__ import annotations

import re

from app.schemas.action_intent import ActionIntent, ActionIntentType, IntentSignal

# -- Strong STAY patterns (confidence = 0.95) — checked first ----------------
_STRONG_STAY_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(p), p)
    for p in [
        r"不想出去",
        r"不想出门",
        r"哪也不想去",
        r"哪都不想去",
        r"想躺着",
        r"不想动",
        r"想待着",
        r"想回家",
        r"就想.*待着",
    ]
]

# -- Weak STAY patterns (confidence = 0.55) -----------------------------------
_WEAK_STAY_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(p), p)
    for p in [
        r"有点不太想动",
        r"好像不太想出去",
        r"大概不想出门",
        r"不太想动",
        r"似乎不想出门",
        r"可能不想出去",
    ]
]

# -- Strong GO_OUT patterns (confidence = 0.95) -------------------------------
_STRONG_GO_OUT_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(p), p)
    for p in [
        r"想出去",
        r"想走走",
        r"想透气",
        r"出去透透气",
        r"想出门",
        r"出去转转",
        r"出去逛逛",
        r"想拍照",
        r"想散心",
        r"想换个地方",
        r"想.*走一走",
        r"想去.*看看",
        r"想溜达",
    ]
]

# -- Weak GO_OUT patterns (confidence = 0.55) ---------------------------------
_WEAK_GO_OUT_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(p), p)
    for p in [
        r"好像想出去",
        r"有点想走走",
        r"可能想出门",
        r"似乎想出去",
        r"大概想走走",
        r"或许想出门",
        r"好像想走走",
        r"好像想出门",
        r"好像想透气",
    ]
]

# -- Ambivalence markers (ambivalence = 0.8) ----------------------------------
_AMBIVALENCE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(p), p)
    for p in [
        r"不知道要不要",
        r"有点矛盾",
        r"纠结",
        r"想出去.*不想动",
        r"又想.*又不想",
        r"想走.*又懒得",
    ]
]


def _match_patterns(
    text: str,
    patterns: list[tuple[re.Pattern, str]],
) -> list[str]:
    """Return all matched pattern strings for text."""
    return [raw for pat, raw in patterns if pat.search(text)]


def _is_negated_go_out(text: str, go_out_matches: list[str]) -> bool:
    """Check if GO_OUT matches are substrings of a negated STAY expression.

    e.g. "不想出门" matches GO_OUT "想出门" but is actually STAY "不想出门".
    """
    for match in go_out_matches:
        idx = text.find(match)
        if idx > 0 and text[idx - 1] in ("不", "没"):
            return True
    return False


def detect_action_intent(user_input: str) -> ActionIntent:
    """V1: Detect action intent — backward compatible.

    Returns ActionIntent (binary: detected + intent_type).
    Delegates to detect_intent_signal() internally.
    """
    signal = detect_intent_signal(user_input)
    return ActionIntent(
        detected=signal.detected,
        intent_type=signal.intent_type,
        matched_pattern=signal.matched_patterns[0] if signal.matched_patterns else None,
    )


def detect_intent_signal(user_input: str) -> IntentSignal:
    """V2: Detect action intent with confidence and ambivalence.

    Detection order:
      1. Ambivalence check (conflicting signals)
      2. Strong STAY patterns (high confidence)
      3. Strong GO_OUT patterns (high confidence)
      4. Weak STAY patterns (low confidence)
      5. Weak GO_OUT patterns (low confidence)
      6. Fallback: UNKNOWN (zero confidence)

    Pure function — no side effects, no LLM, < 1ms.
    """
    if not user_input or not user_input.strip():
        return IntentSignal(
            intent_type=ActionIntentType.UNKNOWN,
            confidence=0.0,
            ambivalence=0.0,
        )

    # Check ambivalence first
    ambivalent_matches = _match_patterns(user_input, _AMBIVALENCE_PATTERNS)
    if ambivalent_matches:
        return IntentSignal(
            intent_type=ActionIntentType.UNKNOWN,
            confidence=0.0,
            ambivalence=0.8,
            matched_patterns=ambivalent_matches,
        )

    # Weak patterns checked BEFORE strong to catch hedged language
    # e.g. "好像想出去" should be weak GO_OUT (0.55), not strong GO_OUT (0.95)
    weak_stay = _match_patterns(user_input, _WEAK_STAY_PATTERNS)
    if weak_stay:
        return IntentSignal(
            intent_type=ActionIntentType.STAY,
            confidence=0.55,
            ambivalence=0.0,
            matched_patterns=weak_stay,
        )

    weak_go = _match_patterns(user_input, _WEAK_GO_OUT_PATTERNS)
    if weak_go:
        return IntentSignal(
            intent_type=ActionIntentType.GO_OUT,
            confidence=0.55,
            ambivalence=0.0,
            matched_patterns=weak_go,
        )

    # Strong patterns — with negation filter for STAY/GO_OUT conflicts
    stay_matches = _match_patterns(user_input, _STRONG_STAY_PATTERNS)
    go_out_matches = _match_patterns(user_input, _STRONG_GO_OUT_PATTERNS)

    # Filter out GO_OUT matches that are negated (e.g., "不想出门" contains "想出门")
    if stay_matches and go_out_matches:
        if _is_negated_go_out(user_input, go_out_matches):
            go_out_matches = []

    if stay_matches and go_out_matches:
        # True ambivalence: both strong signals present
        return IntentSignal(
            intent_type=ActionIntentType.STAY,
            confidence=0.5,
            ambivalence=0.8,
            matched_patterns=stay_matches + go_out_matches,
        )

    # Strong STAY
    if stay_matches:
        return IntentSignal(
            intent_type=ActionIntentType.STAY,
            confidence=0.95,
            ambivalence=0.0,
            matched_patterns=stay_matches,
        )

    # Strong GO_OUT
    if go_out_matches:
        return IntentSignal(
            intent_type=ActionIntentType.GO_OUT,
            confidence=0.95,
            ambivalence=0.0,
            matched_patterns=go_out_matches,
        )

    # No match
    return IntentSignal(
        intent_type=ActionIntentType.UNKNOWN,
        confidence=0.0,
        ambivalence=0.0,
    )
