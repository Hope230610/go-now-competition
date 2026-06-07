"""PreferenceProfileBuilder — generates PreferenceProfile from active signals.

Produces a snapshot of a user's active preference signals, filtered
by minimum confidence threshold. Used by adaptive scoring and
intervention to modulate recommendations.

Governance: profile is a snapshot, not a permanent label. It reflects
current evidence and naturally decays over time.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.preferences import PreferenceProfile, PreferenceSignalRead
from app.services.preferences.signal_decay import filter_active_signals


class PreferenceProfileBuilder:
    """Builds a PreferenceProfile from a list of preference signals.

    Pure computation — no DB access. Takes raw signals (possibly with
    decay applied) and produces a filtered, usable profile.
    """

    def build(
        self,
        user_id: int,
        signals: list[PreferenceSignalRead],
        now: datetime | None = None,
    ) -> PreferenceProfile:
        """Build a PreferenceProfile from signals.

        Filters out signals below minimum confidence threshold (0.1).
        Returns an empty profile if no signals meet the threshold.

        Args:
            user_id: the user's ID
            signals: list of all signals (including decayed ones)
            now: current timestamp for profile generation time

        Returns:
            PreferenceProfile with only active signals
        """
        now = now or datetime.now(timezone.utc)
        active = filter_active_signals(signals)

        return PreferenceProfile(
            user_id=user_id,
            signals=active,
            generated_at=now,
        )

    def get_signal_value(
        self,
        profile: PreferenceProfile,
        signal_key: str,
        default: float = 0.5,
    ) -> float:
        """Get a specific signal value from a profile.

        Returns the signal value if present and active, otherwise default.
        """
        for signal in profile.signals:
            if signal.signal_key == signal_key:
                return signal.value
        return default

    def get_signal_confidence(
        self,
        profile: PreferenceProfile,
        signal_key: str,
    ) -> float:
        """Get a specific signal's confidence from a profile.

        Returns 0.0 if signal is not present.
        """
        for signal in profile.signals:
            if signal.signal_key == signal_key:
                return signal.confidence
        return 0.0

    def has_signal_above_threshold(
        self,
        profile: PreferenceProfile,
        signal_key: str,
        threshold: float = 0.3,
    ) -> bool:
        """Check if a signal exists in the profile above a confidence threshold."""
        for signal in profile.signals:
            if signal.signal_key == signal_key and signal.confidence >= threshold:
                return True
        return False

    def count_active_signals(self, profile: PreferenceProfile) -> int:
        """Count the number of active signals in a profile."""
        return len(profile.signals)
