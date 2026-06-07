"""Tests for Recovery Sequence Domain Model."""

from app.domain.emotion.recovery_sequence import (
    RecoveryPhase,
    RecoverySequenceDomain,
    get_recovery_curve,
    get_recovery_phases,
    STRESS_RECOVERY,
    ENERGY_RECOVERY,
    CALM_RECOVERY,
    STIMULATION_CURVE,
    UPLIFT_CURVE,
    CONNECTION_CURVE,
    CELEBRATION_CURVE,
    SAVOR_CURVE,
    FALLBACK_CURVE,
)


class TestRecoveryCurves:
    """Test predefined recovery curves."""

    def test_stress_recovery_structure(self):
        assert STRESS_RECOVERY.name == "stress_recovery"
        assert len(STRESS_RECOVERY.phases) == 3
        assert STRESS_RECOVERY.phases[0].phase == RecoveryPhase.RELEASE
        assert STRESS_RECOVERY.phases[1].phase == RecoveryPhase.CALM
        assert STRESS_RECOVERY.phases[2].phase == RecoveryPhase.RETURN

    def test_energy_recovery_structure(self):
        assert ENERGY_RECOVERY.name == "energy_recovery"
        assert ENERGY_RECOVERY.phases[0].phase == RecoveryPhase.REST

    def test_all_curves_have_valid_duration_ratios(self):
        for curve in [
            STRESS_RECOVERY, ENERGY_RECOVERY, CALM_RECOVERY,
            STIMULATION_CURVE, UPLIFT_CURVE, CONNECTION_CURVE,
            CELEBRATION_CURVE, SAVOR_CURVE,
        ]:
            total = sum(p.duration_ratio for p in curve.phases)
            assert abs(total - 1.0) < 0.01, f"{curve.name} duration_ratio sum = {total}"

    def test_all_curves_have_valid_scene_affinity(self):
        for curve in [
            STRESS_RECOVERY, ENERGY_RECOVERY, CALM_RECOVERY,
            STIMULATION_CURVE, UPLIFT_CURVE, CONNECTION_CURVE,
            CELEBRATION_CURVE, SAVOR_CURVE,
        ]:
            for phase in curve.phases:
                for scene, score in phase.scene_affinity.items():
                    assert 0.0 <= score <= 1.0, (
                        f"{curve.name}/{phase.phase.value}/{scene} = {score}"
                    )


class TestGetRecoveryCurve:
    """Test emotion → curve mapping."""

    def test_stress_maps_to_stress_recovery(self):
        curve = get_recovery_curve("stress")
        assert curve.name == "stress_recovery"

    def test_fatigue_maps_to_energy_recovery(self):
        curve = get_recovery_curve("fatigue")
        assert curve.name == "energy_recovery"

    def test_anxiety_maps_to_calm_recovery(self):
        curve = get_recovery_curve("anxiety")
        assert curve.name == "calm_recovery"

    def test_boredom_maps_to_stimulation(self):
        curve = get_recovery_curve("boredom")
        assert curve.name == "stimulation_curve"

    def test_unknown_emotion_returns_fallback(self):
        curve = get_recovery_curve("completely_unknown")
        assert curve == FALLBACK_CURVE

    def test_case_insensitive(self):
        assert get_recovery_curve("STRESS").name == "stress_recovery"
        assert get_recovery_curve("Fatigue").name == "energy_recovery"


class TestGetRecoveryPhases:
    """Test convenience wrapper."""

    def test_stress_phases(self):
        phases = get_recovery_phases("stress")
        assert phases == ["release", "calm", "return"]

    def test_fatigue_phases(self):
        phases = get_recovery_phases("fatigue")
        assert phases == ["rest", "calm", "return"]
