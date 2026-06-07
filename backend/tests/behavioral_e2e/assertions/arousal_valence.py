"""Check arousal-valence consistency between user state and recommendation."""

from __future__ import annotations


class ArousalValenceChecker:
    """Validate that recommendation arousal/valence aligns with user emotional state."""

    def check_consistency(
        self,
        user_arousal: float,
        user_valence: float,
        rec_arousal: float,
        rec_valence: float,
    ) -> dict:
        """Check arousal and valence consistency between user and recommendation.

        Rules:
          - Low arousal user (<=0.4) -> recommendation arousal must be <= 0.4
          - Sad user (valence < 0) -> recommendation valence <= user_valence + 0.4
        """
        violations: list[str] = []

        if user_arousal <= 0.4 and rec_arousal > 0.4:
            violations.append(
                f"low arousal user ({user_arousal:.2f}) received high arousal rec ({rec_arousal:.2f})"
            )

        if user_valence < 0 and rec_valence > user_valence + 0.4:
            violations.append(
                f"sad user (valence={user_valence:.2f}) received overly positive rec (valence={rec_valence:.2f}, limit={user_valence + 0.4:.2f})"
            )

        return {"pass": len(violations) == 0, "violations": violations}
