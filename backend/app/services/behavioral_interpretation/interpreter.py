"""Behavioral Interpretation Layer — derives meaning from raw behavior events.

Interprets behavioral patterns as higher-level signals: hesitation,
recovery seeking, emotional anchoring, stimulation resistance.
All interpretations are deterministic and auditable.

Governance: interpretations describe behavioral patterns, not
psychological states or clinical diagnoses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.services.preferences.signal_registry import (
    CHOICE_OVERLOAD_SENSITIVITY,
    HESITATION_TENDENCY,
    SOLITUDE_RECOVERY,
)


@dataclass
class BehavioralInterpretation:
    """A single behavioral interpretation derived from event patterns."""

    interpretation_key: str
    evidence_events: list[int] = field(default_factory=list)
    confidence: float = 0.0
    valence: float = 0.0  # -1.0 to 1.0

    def __repr__(self) -> str:
        return (
            f"<Interpretation {self.interpretation_key} "
            f"conf={self.confidence:.2f} evidence={len(self.evidence_events)}>"
        )


# Mapping from interpretation keys to their signal contributions
# Each entry: (signal_key, weight) — how much this interpretation
# contributes to the named preference signal
INTERPRETATION_SIGNAL_MAP: dict[str, list[tuple[str, float]]] = {
    "hesitation_state": [
        (HESITATION_TENDENCY, 0.4),
        (CHOICE_OVERLOAD_SENSITIVITY, 0.3),
    ],
    "low_pressure_recovery_seeking": [
        (SOLITUDE_RECOVERY, 0.3),
    ],
    "emotional_anchor": [],
    "category_anchor": [],
    "stimulation_resistance": [
        (CHOICE_OVERLOAD_SENSITIVITY, 0.2),
    ],
}


def _confidence_with_ramp(
    signal_strength: float,
    pattern_count: int,
) -> float:
    """Compute interpretation confidence with ramp based on pattern frequency.

    First observation capped at 0.3. Ramps toward 0.8 with repeated patterns.
    """
    if pattern_count <= 1:
        return min(0.3, signal_strength * 0.3)
    # Ramp: 0.3 + (pattern_count - 1) × 0.1, capped at 0.8
    ramped = 0.3 + min(pattern_count - 1, 5) * 0.1
    return min(0.8, ramped * signal_strength)


class BehavioralInterpreter:
    """Rule-based interpretation engine for behavior events.

    Pure computation — no DB access, no side effects. Takes enriched
    event list and emotion valence, returns interpretation list.
    """

    def interpret(
        self,
        events: list[dict],
        emotion_valence: float = 0.0,
    ) -> list[BehavioralInterpretation]:
        """Produce all applicable interpretations from event history.

        Args:
            events: enriched event dicts with keys: id, event_type, place_id,
                    place_type, event_data (dict), created_at (datetime)
            emotion_valence: current emotion valence (-1.0 to 1.0)

        Returns:
            List of BehavioralInterpretation objects
        """
        results: list[BehavioralInterpretation] = []

        self._detect_hesitation(events, results)
        self._detect_recovery_seeking(events, emotion_valence, results)
        self._detect_emotional_anchoring(events, results)
        self._detect_stimulation_resistance(events, results)

        return results

    # ------------------------------------------------------------------
    # Hesitation detection
    # ------------------------------------------------------------------

    def _detect_hesitation(
        self,
        events: list[dict],
        results: list[BehavioralInterpretation],
    ) -> None:
        """High dwell (>15s) with <1 follow-through action across 3+ events."""
        dwells = [e for e in events if e.get("event_type") == "dwell"]
        meaningful_dwells = []
        for d in dwells:
            ed = d.get("event_data", {})
            dwell_secs = ed.get("dwell_seconds", 0)
            if isinstance(dwell_secs, (int, float)) and dwell_secs > 15:
                meaningful_dwells.append(d)

        if len(meaningful_dwells) < 3:
            return

        # Count dwells that had follow-through (save/visit within 24h)
        no_action_count = 0
        evidence_ids: list[int] = []

        for d in meaningful_dwells:
            d_pid = d.get("place_id")
            d_time = d.get("created_at")
            d_id = d.get("id")
            has_action = False

            if d_pid and d_time:
                for e in events:
                    if e.get("event_type") in ("save", "visit") and e.get("place_id") == d_pid:
                        e_time = e.get("created_at")
                        if e_time and d_time and abs((e_time - d_time).total_seconds()) < 86400:
                            has_action = True
                            break

            if not has_action:
                no_action_count += 1
                if d_id is not None:
                    evidence_ids.append(d_id)

        if no_action_count < 3:
            return

        ratio = no_action_count / len(meaningful_dwells)
        confidence = _confidence_with_ramp(ratio, no_action_count)

        results.append(BehavioralInterpretation(
            interpretation_key="hesitation_state",
            evidence_events=evidence_ids,
            confidence=round(confidence, 4),
            valence=0.0,
        ))

    # ------------------------------------------------------------------
    # Recovery seeking detection
    # ------------------------------------------------------------------

    def _detect_recovery_seeking(
        self,
        events: list[dict],
        emotion_valence: float,
        results: list[BehavioralInterpretation],
    ) -> None:
        """3+ saves of cafe/quiet places within 7 days during negative valence."""
        now = datetime.now(timezone.utc)
        window_days = 7

        recent_saves = [
            e for e in events
            if e.get("event_type") == "save"
            and e.get("created_at")
            and (now - e["created_at"]).days <= window_days
        ]

        if len(recent_saves) < 3:
            return

        quiet_types = {"cafe", "coffee", "bookstore", "library", "museum", "gallery", "temple"}
        quiet_saves = [
            e for e in recent_saves
            if e.get("place_type", "").lower() in quiet_types
        ]

        if len(quiet_saves) < 3:
            return

        evidence_ids = [e["id"] for e in quiet_saves if e.get("id") is not None]
        ratio = len(quiet_saves) / len(recent_saves)

        # Reduce confidence during positive valence (user may just like cafes)
        confidence = _confidence_with_ramp(ratio, len(quiet_saves))
        if emotion_valence > 0.3:
            confidence = max(0.0, confidence - 0.3)

        results.append(BehavioralInterpretation(
            interpretation_key="low_pressure_recovery_seeking",
            evidence_events=evidence_ids,
            confidence=round(confidence, 4),
            valence=emotion_valence,
        ))

    # ------------------------------------------------------------------
    # Emotional anchoring detection
    # ------------------------------------------------------------------

    def _detect_emotional_anchoring(
        self,
        events: list[dict],
        results: list[BehavioralInterpretation],
    ) -> None:
        """Repeated visits to same place (3+) or same activity_type (5+)."""
        visit_events = [e for e in events if e.get("event_type") == "visit"]

        # Same place_id anchoring
        place_visits: dict[int, list[int]] = {}
        for e in visit_events:
            pid = e.get("place_id")
            eid = e.get("id")
            if pid is not None and eid is not None:
                place_visits.setdefault(pid, []).append(eid)

        for pid, eids in place_visits.items():
            if len(eids) >= 3:
                confidence = _confidence_with_ramp(0.8, len(eids))
                results.append(BehavioralInterpretation(
                    interpretation_key="emotional_anchor",
                    evidence_events=eids,
                    confidence=round(confidence, 4),
                    valence=0.0,
                ))

        # Same activity_type anchoring
        type_visits: dict[str, list[int]] = {}
        for e in visit_events:
            pt = e.get("place_type")
            eid = e.get("id")
            if pt and eid is not None:
                type_visits.setdefault(pt, []).append(eid)

        for pt, eids in type_visits.items():
            if len(eids) >= 5:
                confidence = _confidence_with_ramp(0.6, len(eids))
                results.append(BehavioralInterpretation(
                    interpretation_key="category_anchor",
                    evidence_events=eids,
                    confidence=round(confidence, 4),
                    valence=0.0,
                ))

    # ------------------------------------------------------------------
    # Stimulation resistance detection
    # ------------------------------------------------------------------

    def _detect_stimulation_resistance(
        self,
        events: list[dict],
        results: list[BehavioralInterpretation],
    ) -> None:
        """3+ dismissals of high-stimulation places within 14 days."""
        now = datetime.now(timezone.utc)
        window_days = 14
        high_stim_types = {"bar", "night_market", "mall", "event_space", "restaurant"}

        recent_dismissals = [
            e for e in events
            if e.get("event_type") == "dismiss"
            and e.get("created_at")
            and (now - e["created_at"]).days <= window_days
        ]

        if len(recent_dismissals) < 3:
            return

        high_stim_dismissals = [
            e for e in recent_dismissals
            if e.get("place_type", "").lower() in high_stim_types
        ]

        if len(high_stim_dismissals) < 3:
            return

        evidence_ids = [e["id"] for e in high_stim_dismissals if e.get("id") is not None]
        ratio = len(high_stim_dismissals) / len(recent_dismissals)
        confidence = _confidence_with_ramp(ratio, len(high_stim_dismissals))

        results.append(BehavioralInterpretation(
            interpretation_key="stimulation_resistance",
            evidence_events=evidence_ids,
            confidence=round(confidence, 4),
            valence=0.0,
        ))


def interpret_events(
    events: list[dict],
    emotion_valence: float = 0.0,
) -> list[BehavioralInterpretation]:
    """Adapter: module-level entry point for the interpretation stage.

    Instantiates BehavioralInterpreter and delegates to .interpret().
    The orchestration stage imports this function, not the class.
    """
    return BehavioralInterpreter().interpret(events, emotion_valence)
