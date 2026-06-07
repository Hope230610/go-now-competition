"""Behavior schemas — Pydantic models for Behavior Control Layer v1.

Defines the data contracts between:
  BehaviorProbabilityEstimator → PolicyEngine → InterventionDial → Pipeline
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class BehaviorProbability:
    """Behavior probability distribution for the current session.

    Output of BehaviorProbabilityEstimator.
    Probabilities should sum to ~1.0 (p_go_out + p_stay_home + p_delay_action).
    """

    p_go_out: float = 0.5
    p_stay_home: float = 0.3
    p_delay_action: float = 0.2
    confidence: float = 0.5
    signal_quality: str = "cold_start"  # cold_start | low | high


@dataclass
class PolicyDecision:
    """Intervention policy decision for the current session.

    Output of PolicyEngine.
    """

    policy: str = "neutral_suggestion"
    strength: float = 0.5
    reasoning: str = ""
    policy_source: str = "rule"  # rule | experiment | override


@dataclass
class InterventionProfile:
    """Execution parameters derived from PolicyDecision + context.

    Output of InterventionDial.
    Controls how the pipeline executes (what to show, how much pressure).
    """

    policy: str = "neutral_suggestion"
    strength: float = 0.5
    info_density: int = 2  # max recommendation items (1-3)
    empathy_weight: float = 0.5
    action_weight: float = 0.5
    memory_weight: float = 0.3
    pressure_ceiling: float = 0.8  # hard cap — never exceed
    motivation_style: str = "neutral"
    skip_pipeline_steps: list[str] = field(default_factory=list)
    inject_memory: bool = False
    novelty_boost: float = 0.0

    def should_skip(self, step_name: str) -> bool:
        return step_name in self.skip_pipeline_steps
