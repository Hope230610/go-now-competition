"""Behavior Runtime Kernel — orchestration layer for ActionSession lifecycle.

Centers behavioral processing around ActionSession state transitions.
Replaces route-handler script chaining with stage-driven execution.
"""

from app.services.behavior.runtime.kernel import BehaviorRuntimeKernel
from app.services.behavior.runtime.events import RuntimeEvent
from app.services.behavior.runtime.behavioral_phase import BehavioralPhase
from app.services.behavior.runtime.adapter import RuntimeAdapter

__all__ = [
    "BehaviorRuntimeKernel",
    "RuntimeEvent",
    "BehavioralPhase",
    "RuntimeAdapter",
]
