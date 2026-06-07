"""Circulation stage: reality alignment.

Detects self-reinforcing loops and applies corrections.
Failure: no correction (unsafe to skip).
"""

from __future__ import annotations

from typing import Any

from app.services.orchestration.circulation_job import CirculationJob


async def reality_alignment_stage(
    job: CirculationJob,
    context: dict[str, Any],
) -> Any:
    """Check for self-reinforcing loops and apply reality corrections."""
    longitudinal_state = context.get("longitudinal_state", {})
    recommendation_history = context.get("recommendation_history", [])

    if not longitudinal_state or len(recommendation_history) < 3:
        context["reality_alignment"] = {"loop_detected": False, "corrections": []}
        return context["reality_alignment"]

    from app.services.reality_alignment.loop_detector import LoopDetector
    from app.services.reality_alignment.reality_calibrator import RealityCalibrator

    detector = LoopDetector()
    loops = detector.detect_loops(
        longitudinal_state=longitudinal_state,
        recommendation_history=recommendation_history,
    )

    corrections = []
    if loops:
        calibrator = RealityCalibrator()
        corrections = calibrator.compute_corrections(loops)

    result = {
        "loop_detected": bool(loops),
        "loops": loops,
        "corrections": corrections,
    }
    context["reality_alignment"] = result
    return result
