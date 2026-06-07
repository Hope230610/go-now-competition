"""SignalExtractor — rule-based extraction of preference signals from behavior events.

Extracts preference signals from UserBehaviorEvent records using defined
mappings from event patterns to signal keys. All extraction is deterministic
and bounded to the closed taxonomy.

Governance: extraction only produces signals defined in signal_registry.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.services.preferences.signal_registry import (
    AFTER_WORK_RECOVERY,
    AMBIENT_RECOVERY,
    CHOICE_OVERLOAD_SENSITIVITY,
    COFFEE_RECOVERY,
    EXPLORATION_TENDENCY,
    HESITATION_TENDENCY,
    INDOOR_AFFINITY,
    LATE_NIGHT_ACTIVITY,
    MOVEMENT_RECOVERY,
    NATURE_AFFINITY,
    NIGHT_SPACE_AFFINITY,
    NOVELTY_TOLERANCE,
    OUTDOOR_AFFINITY,
    QUIET_SPACE_AFFINITY,
    ROUTINE_DEPENDENCE,
    SHORT_ESCAPE_PREFERENCE,
    SOLITUDE_RECOVERY,
    SOCIAL_SPACE_AFFINITY,
    WALKING_RECOVERY,
    WEEKEND_ESCAPE_PATTERN,
    SIGNAL_KEYS,
    is_valid_signal_key,
)

# ---------------------------------------------------------------------------
# Place type → environment affinity signal mapping
# ---------------------------------------------------------------------------
INDOOR_TYPES = {"cafe", "bookstore", "museum", "library", "gallery", "restaurant", "bar", "coworking"}
OUTDOOR_TYPES = {"park", "garden", "trail", "beach", "mountain", "lake", "riverbank", "hiking"}
QUIET_TYPES = {"cafe", "bookstore", "library", "museum", "gallery", "temple"}
SOCIAL_TYPES = {"bar", "restaurant", "mall", "night_market", "event_space"}
NIGHT_TYPES = {"bar", "night_market", "rooftop", "night_market"}
NATURE_TYPES = {"park", "garden", "trail", "beach", "mountain", "lake", "riverbank", "forest"}

# Event type → weight multiplier
EVENT_WEIGHTS = {
    "visit": 1.0,
    "save": 1.5,
    "unsave": -0.3,
    "click_through": 0.5,
    "dwell": 0.3,
    "dismiss": -0.5,
}

# Dwell threshold (seconds) to count as meaningful engagement
DWELL_THRESHOLD_SECONDS = 3


@dataclass
class ExtractedSignal:
    """Intermediate signal extraction result before aggregation."""

    signal_key: str
    raw_value: float
    event_ids: list[int] = field(default_factory=list)
    event_count: int = 0


def _place_type_matches(place_type: str | None, type_set: set[str]) -> bool:
    if not place_type:
        return False
    return place_type.lower() in type_set


def _event_weight(event_type: str) -> float:
    return EVENT_WEIGHTS.get(event_type, 0.0)


def _is_meaningful_dwell(event_data: dict | None) -> bool:
    if not event_data:
        return False
    dwell = event_data.get("dwell_seconds", 0)
    return isinstance(dwell, (int, float)) and dwell >= DWELL_THRESHOLD_SECONDS


def _ensure_datetime(value: Any) -> datetime | None:
    """Parse created_at to datetime if it's a string; pass through if already datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except (ValueError, TypeError):
            return None
    return None


class SignalExtractor:
    """Rule-based extraction of preference signals from behavior events.

    Pure computation — no DB access, no side effects. Takes a list of
    enriched event dicts and returns extracted signals keyed by signal_key.
    """

    def extract_all(
        self,
        events: list[dict],
        emotion_valence: float = 0.0,
    ) -> dict[str, ExtractedSignal]:
        """Extract all preference signals from enriched behavior events.

        Args:
            events: list of dicts with keys: id, event_type, place_type,
                    event_data, created_at (datetime)
            emotion_valence: current session emotion valence (-1.0 to 1.0)

        Returns:
            dict mapping signal_key → ExtractedSignal
        """
        result: dict[str, ExtractedSignal] = {}

        self._extract_environment_preferences(events, result)
        self._extract_decision_style(events, result)
        self._extract_recovery_patterns(events, result, emotion_valence)
        self._extract_behavioral_rhythm(events, result)

        return result

    # ------------------------------------------------------------------
    # A. Environment Preference extraction
    # ------------------------------------------------------------------

    def _extract_environment_preferences(
        self,
        events: list[dict],
        result: dict[str, ExtractedSignal],
    ) -> None:
        signal_map: dict[str, set[str]] = {
            INDOOR_AFFINITY: INDOOR_TYPES,
            OUTDOOR_AFFINITY: OUTDOOR_TYPES,
            QUIET_SPACE_AFFINITY: QUIET_TYPES,
            SOCIAL_SPACE_AFFINITY: SOCIAL_TYPES,
            NIGHT_SPACE_AFFINITY: NIGHT_TYPES,
            NATURE_AFFINITY: NATURE_TYPES,
        }

        counts: dict[str, dict[str, int]] = {k: {"total": 0, "match": 0} for k in signal_map}
        event_ids_map: dict[str, list[int]] = {k: [] for k in signal_map}

        for event in events:
            event_type = event.get("event_type", "")
            place_type = event.get("place_type")
            event_id = event.get("id")
            weight = _event_weight(event_type)
            if weight == 0:
                continue

            for signal_key, type_set in signal_map.items():
                if _place_type_matches(place_type, type_set):
                    counts[signal_key]["match"] += 1
                    if event_id is not None:
                        event_ids_map[signal_key].append(event_id)
                counts[signal_key]["total"] += 1

        for signal_key in signal_map:
            total = counts[signal_key]["total"]
            match = counts[signal_key]["match"]
            if total == 0:
                continue
            raw_value = match / total
            result[signal_key] = ExtractedSignal(
                signal_key=signal_key,
                raw_value=min(1.0, max(0.0, raw_value)),
                event_ids=event_ids_map[signal_key],
                event_count=total,
            )

    # ------------------------------------------------------------------
    # B. Decision Style extraction
    # ------------------------------------------------------------------

    def _extract_decision_style(
        self,
        events: list[dict],
        result: dict[str, ExtractedSignal],
    ) -> None:
        # Exploration tendency: diversity of place_types visited
        place_types = set()
        for event in events:
            if event.get("event_type") in ("visit", "save"):
                pt = event.get("place_type")
                if pt:
                    place_types.add(pt)
        total_visits = sum(
            1 for e in events
            if e.get("event_type") in ("visit", "save") and e.get("place_type")
        )
        if total_visits >= 3:
            diversity = min(1.0, len(place_types) / 5.0)
            result[EXPLORATION_TENDENCY] = ExtractedSignal(
                signal_key=EXPLORATION_TENDENCY,
                raw_value=diversity,
                event_count=total_visits,
            )

        # Routine dependence: revisits to same place
        place_visits: dict[int | str, int] = {}
        for event in events:
            if event.get("event_type") == "visit":
                pid = event.get("place_id")
                if pid is not None:
                    place_visits[pid] = place_visits.get(pid, 0) + 1
        if total_visits >= 3 and place_visits:
            max_revisit = max(place_visits.values())
            routine_score = min(1.0, max_revisit / max(total_visits, 1))
            result[ROUTINE_DEPENDENCE] = ExtractedSignal(
                signal_key=ROUTINE_DEPENDENCE,
                raw_value=routine_score,
                event_count=total_visits,
            )

        # Novelty tolerance: how often user visits new places
        unique_places = set()
        for event in events:
            if event.get("event_type") in ("visit", "save"):
                pid = event.get("place_id")
                if pid is not None:
                    unique_places.add(pid)
        if total_visits >= 3:
            novelty = min(1.0, len(unique_places) / max(total_visits, 1))
            result[NOVELTY_TOLERANCE] = ExtractedSignal(
                signal_key=NOVELTY_TOLERANCE,
                raw_value=novelty,
                event_count=total_visits,
            )

        # Choice overload sensitivity: high click_through but low save/visit follow-through
        click_throughs = sum(
            1 for e in events if e.get("event_type") == "click_through"
        )
        saves_and_visits = sum(
            1 for e in events if e.get("event_type") in ("save", "visit")
        )
        total_actions = click_throughs + saves_and_visits
        if total_actions >= 5:
            browse_ratio = click_throughs / total_actions
            # High browse ratio → high sensitivity
            result[CHOICE_OVERLOAD_SENSITIVITY] = ExtractedSignal(
                signal_key=CHOICE_OVERLOAD_SENSITIVITY,
                raw_value=min(1.0, browse_ratio),
                event_count=total_actions,
            )

        # Hesitation tendency: high dwell without follow-through
        dwells = [e for e in events if e.get("event_type") == "dwell"]
        dwell_with_action = 0
        dwell_without = 0
        for d in dwells:
            ed = d.get("event_data", {})
            if _is_meaningful_dwell(ed):
                # Check if same place had a save/visit within 24h
                d_pid = d.get("place_id")
                d_time = _ensure_datetime(d.get("created_at"))
                has_action = False
                if d_pid and d_time:
                    for e in events:
                        if e.get("event_type") in ("save", "visit") and e.get("place_id") == d_pid:
                            e_time = _ensure_datetime(e.get("created_at"))
                            if e_time and d_time and abs((e_time - d_time).total_seconds()) < 86400:
                                has_action = True
                                break
                if has_action:
                    dwell_with_action += 1
                else:
                    dwell_without += 1

        total_dwells = dwell_with_action + dwell_without
        if total_dwells >= 3:
            hesitation_ratio = dwell_without / total_dwells
            result[HESITATION_TENDENCY] = ExtractedSignal(
                signal_key=HESITATION_TENDENCY,
                raw_value=min(1.0, hesitation_ratio),
                event_count=total_dwells,
            )

    # ------------------------------------------------------------------
    # C. Recovery Pattern extraction
    # ------------------------------------------------------------------

    def _extract_recovery_patterns(
        self,
        events: list[dict],
        result: dict[str, ExtractedSignal],
        emotion_valence: float,
    ) -> None:
        save_events = [e for e in events if e.get("event_type") == "save"]
        if not save_events:
            return

        now = datetime.now(timezone.utc)
        recent_window = 7  # days

        recent_saves = [
            e for e in save_events
            if _ensure_datetime(e.get("created_at")) and (now - _ensure_datetime(e["created_at"])).days <= recent_window
        ]
        if len(recent_saves) < 3:
            return

        # Map place types to recovery signals
        recovery_map = {
            "walk": WALKING_RECOVERY,
            "hiking": WALKING_RECOVERY,
            "trail": WALKING_RECOVERY,
            "cafe": COFFEE_RECOVERY,
            "coffee": COFFEE_RECOVERY,
            "bookstore": SOLITUDE_RECOVERY,
            "library": SOLITUDE_RECOVERY,
            "museum": AMBIENT_RECOVERY,
            "gallery": AMBIENT_RECOVERY,
            "temple": AMBIENT_RECOVERY,
            "park": MOVEMENT_RECOVERY,
            "garden": MOVEMENT_RECOVERY,
            "gym": MOVEMENT_RECOVERY,
        }

        recovery_counts: dict[str, int] = {}
        for e in recent_saves:
            pt = e.get("place_type", "").lower()
            signal = recovery_map.get(pt)
            if signal:
                recovery_counts[signal] = recovery_counts.get(signal, 0) + 1

        total_saves = len(recent_saves)
        negative_context = emotion_valence < -0.3

        for signal_key, count in recovery_counts.items():
            raw_value = count / total_saves
            # Boost confidence if save happened during negative valence
            if negative_context:
                raw_value = min(1.0, raw_value * 1.3)
            result[signal_key] = ExtractedSignal(
                signal_key=signal_key,
                raw_value=min(1.0, raw_value),
                event_count=count,
            )

    # ------------------------------------------------------------------
    # D. Behavioral Rhythm extraction
    # ------------------------------------------------------------------

    def _extract_behavioral_rhythm(
        self,
        events: list[dict],
        result: dict[str, ExtractedSignal],
    ) -> None:
        if not events:
            return

        # Late night activity: sessions between 22:00-04:00
        late_night_count = 0
        total_counted = 0
        for e in events:
            created = _ensure_datetime(e.get("created_at"))
            if not created:
                continue
            hour = created.hour
            total_counted += 1
            if hour >= 22 or hour < 4:
                late_night_count += 1

        if total_counted >= 3:
            result[LATE_NIGHT_ACTIVITY] = ExtractedSignal(
                signal_key=LATE_NIGHT_ACTIVITY,
                raw_value=late_night_count / total_counted,
                event_count=total_counted,
            )

        # After work recovery: sessions between 17:00-21:00
        after_work_count = 0
        for e in events:
            created = _ensure_datetime(e.get("created_at"))
            if not created:
                continue
            if 17 <= created.hour <= 21:
                after_work_count += 1

        if total_counted >= 3:
            result[AFTER_WORK_RECOVERY] = ExtractedSignal(
                signal_key=AFTER_WORK_RECOVERY,
                raw_value=after_work_count / total_counted,
                event_count=total_counted,
            )

        # Weekend escape pattern: sessions on Saturday/Sunday
        weekend_count = 0
        for e in events:
            created = _ensure_datetime(e.get("created_at"))
            if not created:
                continue
            if created.weekday() >= 5:  # Saturday=5, Sunday=6
                weekend_count += 1

        if total_counted >= 3:
            result[WEEKEND_ESCAPE_PATTERN] = ExtractedSignal(
                signal_key=WEEKEND_ESCAPE_PATTERN,
                raw_value=weekend_count / total_counted,
                event_count=total_counted,
            )

        # Short escape preference: avg stay duration (inferred from event spacing)
        # Use time between consecutive events as a proxy
        timed_events = sorted(
            [_ensure_datetime(e.get("created_at")) for e in events if _ensure_datetime(e.get("created_at"))],
        )
        if len(timed_events) >= 4:
            gaps = []
            for i in range(1, len(timed_events)):
                gap = (timed_events[i] - timed_events[i - 1]).total_seconds()
                gaps.append(gap)
            avg_gap_hours = (sum(gaps) / len(gaps)) / 3600
            # Short escapes: avg gap < 2 hours → high score
            # Long outings: avg gap > 6 hours → low score
            if avg_gap_hours <= 2:
                short_score = 0.9
            elif avg_gap_hours <= 4:
                short_score = 0.6
            elif avg_gap_hours <= 6:
                short_score = 0.4
            else:
                short_score = 0.2
            result[SHORT_ESCAPE_PREFERENCE] = ExtractedSignal(
                signal_key=SHORT_ESCAPE_PREFERENCE,
                raw_value=short_score,
                event_count=len(timed_events),
            )
