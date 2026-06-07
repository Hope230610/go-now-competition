"""Preferences module — signal extraction, aggregation, decay, and profile computation."""

from app.services.preferences.extraction_service import PreferenceExtractionService
from app.services.preferences.preference_profile import PreferenceProfileBuilder
from app.services.preferences.signal_aggregator import SignalAggregator
from app.services.preferences.signal_decay import apply_decay, filter_active_signals
from app.services.preferences.signal_extractor import SignalExtractor
from app.services.preferences.signal_registry import SIGNAL_KEYS, is_valid_signal_key

__all__ = [
    "PreferenceExtractionService",
    "PreferenceProfileBuilder",
    "SignalAggregator",
    "SignalExtractor",
    "SIGNAL_KEYS",
    "apply_decay",
    "filter_active_signals",
    "is_valid_signal_key",
]
