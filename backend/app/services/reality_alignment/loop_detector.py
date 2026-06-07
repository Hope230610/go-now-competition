"""LoopDetector — detects self-reinforcing recommendation loops.

Detects when the user interacts with an environment type only
because the system recommended it (system-initiated vs organic ratio).
Dampens confidence when loops are detected.

Governance: prevents addictive recommendation patterns.
"""

from __future__ import annotations

from dataclasses import dataclass


# Thresholds for loop detection
ORGANIC_RATIO_THRESHOLD = 0.3  # below this = loop suspected
SYSTEM_DRIVEN_RATIO_THRESHOLD = 0.9  # above this = loop confirmed
MIN_INTERACTIONS_FOR_DETECTION = 5


@dataclass
class LoopDetectionResult:
    """Result of loop detection analysis."""
    is_loop_detected: bool = False
    organic_ratio: float = 0.0
    system_driven_ratio: float = 0.0
    confidence_dampening: float = 1.0  # 1.0 = no dampening


class LoopDetector:
    """Detects self-reinforcing recommendation loops.

    Pure computation — no DB access.
    """

    def detect(
        self,
        organic_interactions: int,
        system_recommended_interactions: int,
    ) -> LoopDetectionResult:
        """Detect if recommendations are creating a self-reinforcing loop.

        Args:
            organic_interactions: interactions not preceded by system recommendation
            system_recommended_interactions: interactions preceded by system recommendation

        Returns:
            LoopDetectionResult with detection status and dampening factor
        """
        total = organic_interactions + system_recommended_interactions

        if total < MIN_INTERACTIONS_FOR_DETECTION:
            return LoopDetectionResult()

        organic_ratio = organic_interactions / total
        system_ratio = system_recommended_interactions / total

        is_loop = (
            system_ratio >= SYSTEM_DRIVEN_RATIO_THRESHOLD
            and organic_ratio < ORGANIC_RATIO_THRESHOLD
        )

        # Dampening proportional to how system-driven the interactions are
        if is_loop:
            dampening = max(0.5, 1.0 - (system_ratio - 0.7) * 2.0)
        else:
            dampening = 1.0

        return LoopDetectionResult(
            is_loop_detected=is_loop,
            organic_ratio=round(organic_ratio, 4),
            system_driven_ratio=round(system_ratio, 4),
            confidence_dampening=round(dampening, 4),
        )
