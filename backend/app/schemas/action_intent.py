"""Action Intent — V1 intent taxonomy and data model."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ActionIntentType(str, Enum):
    """V1 action intent taxonomy.

    GO_OUT:  user explicitly expressed desire to go out
    STAY:    user explicitly expressed desire to stay
    UNKNOWN: no explicit intent detected
    """

    GO_OUT = "go_out"
    STAY = "stay"
    UNKNOWN = "unknown"


@dataclass
class ActionIntent:
    """Result of action intent detection.

    Pure data — no behavior, no side effects.
    """

    detected: bool
    intent_type: ActionIntentType
    matched_pattern: str | None = None


@dataclass
class IntentSignal:
    """Enhanced intent detection result with confidence and ambivalence.

    Replaces ActionIntent as the output of intent detection (V2).
    ActionIntent is kept for backward compatibility via intent_type field.
    """

    intent_type: ActionIntentType
    confidence: float = 0.0  # 0.0-1.0, detection confidence
    ambivalence: float = 0.0  # 0.0-1.0, conflicting signal strength
    matched_patterns: list[str] = field(default_factory=list)

    @property
    def detected(self) -> bool:
        """Backward compatibility: True if intent is not UNKNOWN."""
        return self.intent_type != ActionIntentType.UNKNOWN

    @property
    def is_strong(self) -> bool:
        """True if confidence >= 0.7 (strong signal)."""
        return self.confidence >= 0.7

    @property
    def is_weak(self) -> bool:
        """True if confidence < 0.6 (weak or no signal)."""
        return self.confidence < 0.6

    @property
    def is_ambivalent(self) -> bool:
        """True if ambivalence >= 0.6 (conflicting signals)."""
        return self.ambivalence >= 0.6
