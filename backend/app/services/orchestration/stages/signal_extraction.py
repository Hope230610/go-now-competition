"""Circulation stage: preference signal extraction.

Wraps the signal extraction pipeline. Applies EMA aggregation and rolling windows.
Also extracts action confidence signals from action lifecycle events.
Failure: use stale signals, mark degraded.
"""

from __future__ import annotations

from typing import Any

import structlog

from app.services.orchestration.circulation_job import CirculationJob

logger = structlog.get_logger(__name__)

# MBAL: Action event confidence weights
_ACTION_CONFIDENCE_WEIGHTS = {
    "navigation_opened": 0.5,
    "departure_started": 1.0,   # explicit user confirmation
    "arrival_confirmed": 1.0,   # explicit user confirmation
    "action_abandoned": 0.3,
    "return_after_action": 0.2, # low confidence — app reopen only
    "delayed_reflection": 1.0,  # explicit user reflection
}


async def signal_extraction_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Extract preference signals from interpretations and behavior events."""
    from app.services.preferences.signal_extractor import SignalExtractor
    from app.services.preferences.signal_aggregator import aggregate_signals

    interpretations = context.get("interpretations", [])
    events = context.get("intake_events", [])

    if not interpretations and not events:
        logger.debug("signal_extraction.no_input", job_id=job.job_id[:8])
        return context.get("current_signals", {})

    extractor = SignalExtractor()
    raw_signals = []

    # Extract signals from enriched behavior events
    if events:
        extracted_map = extractor.extract_all(events)
        raw_signals.extend(extracted_map.values())

    # MBAL: Extract action confidence signals from action lifecycle events
    action_signals = _extract_action_signals(events)
    if action_signals:
        raw_signals.extend(action_signals)

    if raw_signals:
        aggregated = aggregate_signals(raw_signals)
        context["updated_signals"] = aggregated
        return aggregated

    return context.get("current_signals", {})


def _extract_action_signals(events: list) -> list[dict]:
    """Extract action activation confidence from action lifecycle events.

    Returns weighted signals that feed into the user's behavioral profile.
    """
    action_events = [
        e for e in events
        if _get_event_type(e) in _ACTION_CONFIDENCE_WEIGHTS
    ]

    if not action_events:
        return []

    # Compute aggregate action confidence
    total_weight = 0.0
    positive_weight = 0.0

    for event in action_events:
        et = _get_event_type(event)
        weight = _ACTION_CONFIDENCE_WEIGHTS.get(et, 0.0)
        total_weight += weight
        # Positive signals: departure, arrival, reflection
        if et in ("departure_started", "arrival_confirmed", "delayed_reflection"):
            positive_weight += weight

    if total_weight == 0:
        return []

    # Action activation score: ratio of positive to total, scaled by volume
    activation_score = min(positive_weight / max(total_weight, 1.0), 1.0)

    return [{
        "signal_key": "action_activation",
        "signal_value": activation_score,
        "confidence": min(len(action_events) / 5.0, 1.0),  # volume confidence
        "source": "action_lifecycle",
    }]


def _get_event_type(e: Any) -> str | None:
    """Get event_type from either dict or object."""
    if isinstance(e, dict):
        return e.get("event_type")
    return getattr(e, "event_type", None)
