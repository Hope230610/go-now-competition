"""Reality Alignment — prevents self-reinforcing hallucinated learning.

Governance: user corrections always win. Prevents addictive
recommendation patterns. Per-user isolation.
"""

from app.services.reality_alignment.reality_calibrator import RealityCalibrator
from app.services.reality_alignment.correction_signal_processor import CorrectionSignalProcessor
from app.services.reality_alignment.loop_detector import LoopDetector
from app.services.reality_alignment.uncertainty_scorer import UncertaintyScorer
from app.services.reality_alignment.behavioral_verifier import BehavioralVerifier

__all__ = [
    "RealityCalibrator",
    "CorrectionSignalProcessor",
    "LoopDetector",
    "UncertaintyScorer",
    "BehavioralVerifier",
]
