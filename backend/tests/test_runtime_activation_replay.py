"""Runtime activation replay tests — proves behavioral adaptation works.

Tests the complete chain: estimate_probability → select_policy → calibrate,
simulating multi-day user behavior and asserting output drift.
"""

from datetime import datetime, timedelta, timezone

from app.schemas.behavior import BehaviorProbability, PolicyDecision
from app.services.behavior.intervention_dial import calibrate
from app.services.behavior.policy_engine import select_policy
from app.services.behavior.probability_estimator import estimate_probability


def _make_day_signals(
    day: int,
    momentum: float,
    success_signal: float,
    fatigue: float,
    valence: float,
    emotion_label: str = "neutral",
    last_outing_day: int | None = None,
    feedback_count: int = 0,
    place_type_success: dict | None = None,
) -> dict:
    """Build the kwargs for estimate_probability for a given simulated day."""
    last_outing_at = None
    if last_outing_day is not None:
        last_outing_at = datetime.now(timezone.utc) - timedelta(days=day - last_outing_day)

    return dict(
        success_signal=success_signal,
        momentum=momentum,
        resistance_level=max(0.0, 1.0 - success_signal),
        activation_capacity=min(1.0, 0.3 + success_signal * 0.5),
        fatigue_level=fatigue,
        emotion_valence=valence,
        emotion_intensity=abs(valence) + 0.3,
        recent_patterns=[],
        emotion_label=emotion_label,
        last_outing_at=last_outing_at,
        feedback_count=feedback_count,
        place_type_success=place_type_success,
    )


def test_cold_start_produces_neutral_defaults():
    """Cold-start user gets low p_go_out and cold_start signal quality."""
    result = estimate_probability(
        success_signal=0.0,
        momentum=0.0,
        resistance_level=0.5,
        activation_capacity=0.5,
        fatigue_level=0.0,
        emotion_valence=0.0,
        emotion_intensity=0.5,
        recent_patterns=[],
        emotion_label="neutral",
        last_outing_at=None,
        feedback_count=0,
    )
    assert result.signal_quality == "cold_start"
    assert result.confidence == 0.3  # cold start confidence
    # p_go_out is computed from base rate + modifiers, not fixed at 0.5
    assert 0.05 <= result.p_go_out <= 0.90


def test_post_feedback_enables_real_estimation():
    """Positive trajectory produces real estimation (not cold_start)."""
    cold = estimate_probability(
        success_signal=0.0, momentum=0.0, resistance_level=0.5,
        activation_capacity=0.5, fatigue_level=0.0, emotion_valence=0.0,
        emotion_intensity=0.5, recent_patterns=[], emotion_label="neutral",
        last_outing_at=None, feedback_count=0,
    )
    real = estimate_probability(
        success_signal=0.6,
        momentum=0.3,
        resistance_level=0.3,
        activation_capacity=0.6,
        fatigue_level=0.2,
        emotion_valence=0.4,
        emotion_intensity=0.7,
        recent_patterns=[],
        emotion_label="happy",
        last_outing_at=datetime.now(timezone.utc) - timedelta(days=1),
        feedback_count=5,
        place_type_success={"cafe": 0.8, "park": 0.7},
    )
    assert real.signal_quality != "cold_start"
    assert real.confidence > cold.confidence
    # Positive trajectory should have higher p_go than cold start
    assert real.p_go_out > cold.p_go_out


def test_intervention_dial_valid_profile():
    """calibrate() returns valid profile with normal inputs."""
    policy = PolicyDecision(policy="gentle_push", strength=0.4)
    result = calibrate(
        policy=policy,
        behavior_state="activated",
        fatigue_level=0.1,
        emotion_intensity=0.7,
        emotion_valence=0.3,
    )
    assert result is not None
    assert result.policy == "gentle_push"
    assert result.strength is not None
    assert result.empathy_weight is not None
    assert result.action_weight is not None
    assert 0.0 <= result.empathy_weight <= 1.0
    assert 0.0 <= result.action_weight <= 1.0


def test_seven_day_adaptation_drift():
    """Simulate 7 days: recommendation should change from Day 1 to Day 7."""
    # Day 1: frozen, negative, no history
    day1_signals = _make_day_signals(
        day=1, momentum=-0.3, success_signal=0.1, fatigue=0.6,
        valence=-0.4, emotion_label="sad", feedback_count=0,
    )
    day1_prob = estimate_probability(**day1_signals)
    day1_policy = select_policy(
        probability=day1_prob, behavior_state="frozen",
        momentum=-0.3, emotion_valence=-0.4,
    )

    # Simulate 7 days of progressive improvement
    daily_probs = []
    daily_policies = []
    trajectory = []

    for day in range(1, 8):
        # Progressive improvement: momentum rises, fatigue drops, success grows
        progress = (day - 1) / 6.0  # 0.0 → 1.0
        momentum = -0.3 + progress * 0.8  # -0.3 → 0.5
        success = 0.1 + progress * 0.6  # 0.1 → 0.7
        fatigue = 0.6 - progress * 0.4  # 0.6 → 0.2
        valence = -0.4 + progress * 0.9  # -0.4 → 0.5
        fb_count = max(0, (day - 1) * 2)  # Day 1: 0 (cold), Day 2: 2, Day 3: 4...

        signals = _make_day_signals(
            day=day, momentum=momentum, success_signal=success,
            fatigue=fatigue, valence=valence,
            emotion_label="happy" if valence > 0 else "neutral",
            last_outing_day=day - 1 if day > 1 else None,
            feedback_count=fb_count,
            place_type_success={"cafe": 0.6 + progress * 0.3, "park": 0.4 + progress * 0.4},
        )
        prob = estimate_probability(**signals)
        daily_probs.append(prob)

        # Determine behavior state from momentum/success
        if momentum < -0.1:
            state = "frozen"
        elif momentum < 0.1:
            state = "recovering"
        elif success > 0.5:
            state = "activated"
        else:
            state = "exploratory"

        policy = select_policy(
            probability=prob, behavior_state=state,
            momentum=momentum, emotion_valence=valence,
            trajectory=trajectory,
        )
        daily_policies.append(policy)

        # Record for next day's trajectory
        trajectory.append({"policy": policy.policy, "outcome": "success"})

    # ASSERTIONS
    # 1. Day 7 p_go_out differs from Day 1
    day1_pgo = daily_probs[0].p_go_out
    day7_pgo = daily_probs[6].p_go_out
    assert abs(day7_pgo - day1_pgo) >= 0.1, (
        f"Day 7 p_go_out ({day7_pgo:.3f}) should differ from Day 1 ({day1_pgo:.3f}) by >= 0.1"
    )

    # 2. Policy changed at least once
    policy_names = [p.policy for p in daily_policies]
    assert len(set(policy_names)) > 1, (
        f"Policy should change across 7 days, got: {policy_names}"
    )

    # 3. Day 7 recommendation is different from Day 1
    assert daily_policies[0].policy != daily_policies[-1].policy or (
        abs(daily_policies[0].strength - daily_policies[-1].strength) > 0.05
    ), "Day 7 intervention should differ from Day 1"

    # 4. Cold start only on Day 1
    assert daily_probs[0].signal_quality == "cold_start"
    assert daily_probs[2].signal_quality != "cold_start"  # By Day 3, has feedback
