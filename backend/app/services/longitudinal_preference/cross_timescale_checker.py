"""CrossTimescaleChecker — detects contradictions between timescales.

A contradiction occurs when short-term and long-term values diverge
by more than 0.4. When detected, applies dampening factor (0.7)
to both timescales' confidence until convergence.

Governance: contradiction logging is append-only.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Divergence threshold for contradiction detection
DIVERGENCE_THRESHOLD = 0.4

# Dampening factor applied to confidence when contradiction detected
DAMPENING_FACTOR = 0.7


@dataclass
class ContradictionResult:
    """Result of cross-timescale consistency check."""
    has_contradiction: bool = False
    short_value: float = 0.0
    long_value: float = 0.0
    divergence: float = 0.0
    dampened_short_confidence: float = 0.0
    dampened_long_confidence: float = 0.0


class CrossTimescaleChecker:
    """Detects contradictions between short-term and long-term preference states.

    Pure computation — no DB access.
    """

    def check(
        self,
        short_value: float,
        long_value: float,
        short_confidence: float,
        long_confidence: float,
    ) -> ContradictionResult:
        """Check for contradiction between short and long timescales.

        Args:
            short_value: short-term signal value (0.0-1.0)
            long_value: long-term signal value (0.0-1.0)
            short_confidence: short-term confidence (0.0-1.0)
            long_confidence: long-term confidence (0.0-1.0)

        Returns:
            ContradictionResult with dampened confidences if contradiction
        """
        divergence = abs(short_value - long_value)
        has_contradiction = divergence > DIVERGENCE_THRESHOLD

        if has_contradiction:
            return ContradictionResult(
                has_contradiction=True,
                short_value=short_value,
                long_value=long_value,
                divergence=round(divergence, 4),
                dampened_short_confidence=round(short_confidence * DAMPENING_FACTOR, 4),
                dampened_long_confidence=round(long_confidence * DAMPENING_FACTOR, 4),
            )

        return ContradictionResult(
            has_contradiction=False,
            short_value=short_value,
            long_value=long_value,
            divergence=round(divergence, 4),
            dampened_short_confidence=short_confidence,
            dampened_long_confidence=long_confidence,
        )
