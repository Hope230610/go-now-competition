"""Behavioral loop and instability detection for orchestration observability.

Detects:
- State stagnation (5+ consecutive same state)
- Archetype repetition (3+ sessions)
- Outcome stagnation
- Signal value spikes (>0.3 change)
- Cross-timescale contradictions (>0.4 divergence)

Governance: loop detection prevents self-reinforcing behavioral patterns.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import structlog

logger = structlog.get_logger(__name__)

STATE_STAGNATION_THRESHOLD = 5
ARCHETYPE_REPETITION_THRESHOLD = 3
SPIKE_THRESHOLD = 0.3
CONTRADICTION_THRESHOLD = 0.4


@dataclass
class LoopDetectionResult:
    """Result of behavioral loop detection."""

    loop_detected: bool = False
    loop_type: str | None = None
    details: dict = field(default_factory=dict)


@dataclass
class InstabilityDetectionResult:
    """Result of learning instability detection."""

    instability_detected: bool = False
    events: list[dict] = field(default_factory=list)


def detect_state_stagnation(
    recent_states: list[str],
    user_pseudonym: str = "",
) -> LoopDetectionResult:
    """Check if behavioral state has been stagnant."""
    if len(recent_states) < STATE_STAGNATION_THRESHOLD:
        return LoopDetectionResult()

    last_n = recent_states[-STATE_STAGNATION_THRESHOLD:]
    if len(set(last_n)) == 1:
        logger.warning(
            "loop.state_stagnation",
            user=user_pseudonym,
            state=last_n[0],
            consecutive=len(last_n),
        )
        return LoopDetectionResult(
            loop_detected=True,
            loop_type="state_stagnation",
            details={"state": last_n[0], "count": len(last_n)},
        )
    return LoopDetectionResult()


def detect_archetype_repetition(
    recent_archetypes: list[str],
    user_pseudonym: str = "",
) -> LoopDetectionResult:
    """Check if same archetype is being repeated."""
    if len(recent_archetypes) < ARCHETYPE_REPETITION_THRESHOLD:
        return LoopDetectionResult()

    last_n = recent_archetypes[-ARCHETYPE_REPETITION_THRESHOLD:]
    if len(set(last_n)) == 1:
        logger.warning(
            "loop.archetype_repetition",
            user=user_pseudonym,
            archetype=last_n[0],
            count=len(last_n),
        )
        return LoopDetectionResult(
            loop_detected=True,
            loop_type="archetype_repetition",
            details={"archetype": last_n[0], "count": len(last_n)},
        )
    return LoopDetectionResult()


def detect_outcome_stagnation(
    recent_outcome_scores: list[float],
    user_pseudonym: str = "",
) -> LoopDetectionResult:
    """Check if outcome scores are not improving."""
    if len(recent_outcome_scores) < 5:
        return LoopDetectionResult()

    first_half = recent_outcome_scores[:len(recent_outcome_scores) // 2]
    second_half = recent_outcome_scores[len(recent_outcome_scores) // 2:]

    avg_first = sum(first_half) / len(first_half)
    avg_second = sum(second_half) / len(second_half)

    if avg_second <= avg_first and avg_first > 0:
        improvement = (avg_second - avg_first) / avg_first
        if improvement >= -0.05:  # no meaningful improvement
            logger.warning(
                "loop.outcome_stagnation",
                user=user_pseudonym,
                avg_first=round(avg_first, 3),
                avg_second=round(avg_second, 3),
            )
            return LoopDetectionResult(
                loop_detected=True,
                loop_type="outcome_stagnation",
                details={
                    "avg_first_half": round(avg_first, 3),
                    "avg_second_half": round(avg_second, 3),
                },
            )
    return LoopDetectionResult()


def detect_signal_spikes(
    signal_history: list[dict],
    user_pseudonym: str = "",
) -> InstabilityDetectionResult:
    """Detect sudden signal value spikes."""
    events = []
    for i in range(1, len(signal_history)):
        prev = signal_history[i - 1]
        curr = signal_history[i]
        if prev.get("signal_key") != curr.get("signal_key"):
            continue
        delta = abs(curr.get("value", 0) - prev.get("value", 0))
        if delta > SPIKE_THRESHOLD:
            events.append({
                "type": "signal_spike",
                "signal_key": curr["signal_key"],
                "magnitude": round(delta, 3),
                "from_value": prev.get("value"),
                "to_value": curr.get("value"),
            })

    if events:
        for e in events:
            logger.warning(
                "instability.signal_spike",
                user=user_pseudonym,
                signal=e["signal_key"],
                magnitude=e["magnitude"],
            )

    return InstabilityDetectionResult(
        instability_detected=bool(events),
        events=events,
    )


def detect_cross_timescale_contradictions(
    longitudinal_state: dict[str, dict],
    user_pseudonym: str = "",
) -> InstabilityDetectionResult:
    """Detect contradictions between short-term and long-term timescales."""
    events = []
    for signal_key, timescales in longitudinal_state.items():
        short = timescales.get("short", {})
        long = timescales.get("long", {})

        short_val = short.get("value", 0.5)
        long_val = long.get("value", 0.5)
        divergence = abs(short_val - long_val)

        if divergence > CONTRADICTION_THRESHOLD:
            events.append({
                "type": "cross_timescale_contradiction",
                "signal_key": signal_key,
                "short_value": short_val,
                "long_value": long_val,
                "divergence": round(divergence, 3),
            })

    if events:
        for e in events:
            logger.warning(
                "instability.contradiction",
                user=user_pseudonym,
                signal=e["signal_key"],
                divergence=e["divergence"],
            )

    return InstabilityDetectionResult(
        instability_detected=bool(events),
        events=events,
    )
