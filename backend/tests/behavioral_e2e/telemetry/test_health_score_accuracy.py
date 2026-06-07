"""Behavioral E2E: Health score accuracy tests.

Validates that RuntimeObservatoryService.compute_health_score returns
correct scores for healthy/degraded states and that RemediationDirective
generation maps properly to severity levels.  Uses mock-based isolation
for the individual detector functions to test the scoring formula itself.
"""

import pytest
from unittest.mock import AsyncMock, patch

from app.services.runtime.observatory import (
    RuntimeHealthScore,
    compute_health_score,
)
from app.services.orchestration.remediation import (
    RemediationDirective,
    RemediationAction,
    resolve_directives,
)


# ---------------------------------------------------------------------------
# Helpers — mock factory for compute_health_score
# ---------------------------------------------------------------------------

async def _compute_with_mocks(
    behavioral_db,
    user_id: int,
    loops=None,
    recurrence=None,
    cascade=None,
    decay=None,
    diversity_entropy=0.5,
):
    """Patch all 4 detectors + diversity helper, then call compute_health_score.

    The detection functions live at module level in observatory.py.
    The diversity functions are lazily imported inside compute_health_score
    from app.services.runtime.freshness, so we patch them there.
    """
    loops = loops or []

    mock_loops = AsyncMock(return_value=loops)
    mock_recurrence = AsyncMock(return_value=recurrence)
    mock_cascade = AsyncMock(return_value=cascade)
    mock_decay = AsyncMock(return_value=decay)

    with (
        patch("app.services.runtime.observatory.detect_recommendation_loops", mock_loops),
        patch("app.services.runtime.observatory.detect_emotional_recurrence", mock_recurrence),
        patch("app.services.runtime.observatory.detect_fatigue_cascade", mock_cascade),
        patch("app.services.runtime.observatory.detect_motivation_decay", mock_decay),
        patch(
            "app.services.runtime.freshness.compute_diversity_entropy",
            return_value=diversity_entropy,
        ),
        patch(
            "app.services.runtime.freshness._get_recent_activity_types",
            new_callable=AsyncMock,
            return_value=["cafe", "park"],
        ),
    ):
        score = await compute_health_score(behavioral_db, user_id)
    return score


# ---------------------------------------------------------------------------
# Healthy state tests
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestHealthyState:
    """Health score should be high when no degradation signals are present."""

    async def test_healthy_score_above_threshold(self, behavioral_db):
        """No signals → health_score >= 0.8 and is_healthy is True."""
        result = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            loops=[],
            recurrence=None,
            cascade=None,
            decay=None,
            diversity_entropy=0.5,
        )

        assert isinstance(result, RuntimeHealthScore)
        # base(0.8) + diversity(0.5 * 0.2 = 0.1) = 0.9
        assert result.health_score >= 0.8
        assert result.is_healthy is True
        assert result.degradation_signals == []

    async def test_high_diversity_bonus(self, behavioral_db):
        """Maximum diversity entropy should push score close to 1.0."""
        result = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            diversity_entropy=1.0,
        )

        # base(0.8) + diversity(1.0 * 0.2 = 0.2) = 1.0
        assert result.health_score >= 0.95
        assert result.is_healthy is True

    async def test_low_diversity_reduces_bonus(self, behavioral_db):
        """Low diversity entropy should reduce the bonus."""
        result = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            diversity_entropy=0.0,
        )

        # base(0.8) + diversity(0.0) = 0.8
        assert result.health_score == pytest.approx(0.8, abs=0.05)
        assert result.is_healthy is True


# ---------------------------------------------------------------------------
# Degraded state tests
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestDegradedState:
    """Health score should drop when degradation signals are present."""

    async def test_degraded_score_below_threshold(self, behavioral_db):
        """Multiple signals → health_score <= 0.5 and is_healthy is False."""
        from app.services.runtime.observatory import (
            LoopSignal,
            CascadeSignal,
            RecurrenceSignal,
        )

        result = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            loops=[LoopSignal(archetype="anxiety:warm_presence", session_count=5, severity="critical")],
            recurrence=RecurrenceSignal(emotion="anxiety", consecutive_sessions=6, unresolved=True),
            cascade=CascadeSignal(fatigue_trend="rising", success_trend="falling", consecutive_rising_fatigue=4),
            decay=None,
            diversity_entropy=0.2,
        )

        # base(0.8) + diversity(0.04) - loop(0.3) - recurrence(0.2) - cascade(0.3) = 0.04
        assert result.health_score <= 0.5
        assert result.is_healthy is False
        assert len(result.degradation_signals) >= 2

    async def test_loop_penalty_scales_with_session_count(self, behavioral_db):
        """Higher loop session_count should produce a larger penalty."""
        from app.services.runtime.observatory import LoopSignal

        small_loop = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            loops=[LoopSignal(archetype="boredom:explore", session_count=3, severity="warning")],
            diversity_entropy=0.5,
        )

        large_loop = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            loops=[LoopSignal(archetype="boredom:explore", session_count=5, severity="critical")],
            diversity_entropy=0.5,
        )

        assert large_loop.health_score < small_loop.health_score

    async def test_all_signals_combined_minimum_score(self, behavioral_db):
        """All signals firing should drive score near zero (clamped to 0.0)."""
        from app.services.runtime.observatory import (
            LoopSignal,
            CascadeSignal,
            RecurrenceSignal,
            DecaySignal,
        )

        result = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            loops=[LoopSignal("anxiety:warm", 6, "critical")],
            recurrence=RecurrenceSignal("anxiety", 6, True),
            cascade=CascadeSignal("rising", "falling", 5),
            decay=DecaySignal("declining", 50.0, 10),
            diversity_entropy=0.0,
        )

        assert result.health_score == 0.0
        assert result.is_healthy is False
        assert len(result.degradation_signals) == 4

    async def test_degradation_signal_labels_match_sources(self, behavioral_db):
        """Each degradation signal string should reference the source type."""
        from app.services.runtime.observatory import (
            LoopSignal,
            RecurrenceSignal,
        )

        result = await _compute_with_mocks(
            behavioral_db,
            user_id=1,
            loops=[LoopSignal("fatigue:rest", 4, "warning")],
            recurrence=RecurrenceSignal("sadness", 5, True),
            cascade=None,
            decay=None,
            diversity_entropy=0.5,
        )

        labels = " ".join(result.degradation_signals)
        assert "recommendation_loop" in labels
        assert "emotional_recurrence" in labels


# ---------------------------------------------------------------------------
# RemediationDirective tests
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestRemediationDirectives:
    """Verify resolve_directives maps signals to correct remediation actions."""

    async def test_loop_signal_generates_novelty_directive(self):
        """recommendation_loop signal → INCREASE_NOVELTY_BOOST."""
        signals = {
            "recommendation_loop": {"severity": "warning"},
        }
        directives = resolve_directives(signals)

        assert len(directives) == 1
        assert directives[0].action == RemediationAction.INCREASE_NOVELTY_BOOST
        assert directives[0].severity == "warning"
        assert directives[0].reason == "recommendation_loop_detected"

    async def test_fatigue_cascade_generates_reduce_frequency(self):
        """fatigue_cascade signal → REDUCE_INTERVENTION_FREQUENCY."""
        signals = {
            "fatigue_cascade": {"severity": "critical"},
        }
        directives = resolve_directives(signals)

        assert len(directives) == 1
        assert directives[0].action == RemediationAction.REDUCE_INTERVENTION_FREQUENCY
        assert directives[0].severity == "critical"

    async def test_emotional_recurrence_generates_recovery_state(self):
        """emotional_recurrence signal → FORCE_RECOVERY_STATE."""
        signals = {
            "emotional_recurrence": {"severity": "warning"},
        }
        directives = resolve_directives(signals)

        assert len(directives) == 1
        assert directives[0].action == RemediationAction.FORCE_RECOVERY_STATE

    async def test_motivation_decay_generates_expand_exploration(self):
        """motivation_decay signal → EXPAND_EXPLORATION."""
        signals = {
            "motivation_decay": {"severity": "warning"},
        }
        directives = resolve_directives(signals)

        assert len(directives) == 1
        assert directives[0].action == RemediationAction.EXPAND_EXPLORATION

    async def test_critical_severity_triggers_cooldown(self):
        """Any critical signal should additionally trigger ACTIVATE_COOLDOWN."""
        signals = {
            "recommendation_loop": {"severity": "critical"},
        }
        directives = resolve_directives(signals)

        actions = [d.action for d in directives]
        assert RemediationAction.INCREASE_NOVELTY_BOOST in actions
        assert RemediationAction.ACTIVATE_COOLDOWN in actions

    async def test_multiple_signals_generate_multiple_directives(self):
        """Multiple degradation signals should produce one directive each plus cooldown."""
        signals = {
            "recommendation_loop": {"severity": "warning"},
            "fatigue_cascade": {"severity": "warning"},
            "emotional_recurrence": {"severity": "warning"},
            "motivation_decay": {"severity": "warning"},
        }
        directives = resolve_directives(signals)

        actions = [d.action for d in directives]
        assert RemediationAction.INCREASE_NOVELTY_BOOST in actions
        assert RemediationAction.REDUCE_INTERVENTION_FREQUENCY in actions
        assert RemediationAction.FORCE_RECOVERY_STATE in actions
        assert RemediationAction.EXPAND_EXPLORATION in actions
        # No critical → no cooldown
        assert RemediationAction.ACTIVATE_COOLDOWN not in actions

    async def test_empty_signals_produces_no_directives(self):
        """No degradation signals → empty directive list."""
        directives = resolve_directives({})
        assert directives == []

    async def test_directive_is_dataclass(self):
        """RemediationDirective instances should be proper dataclasses."""
        d = RemediationDirective(
            action=RemediationAction.EXPAND_EXPLORATION,
            reason="test",
            severity="warning",
        )
        assert isinstance(d, RemediationDirective)
        assert d.action == "expand_exploration"
        assert d.parameters is None


# ---------------------------------------------------------------------------
# Health score with real DB seeding (integration)
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestHealthScoreIntegration:
    """Integration tests that seed real DB data and run the full health score."""

    async def test_healthy_db_state_produces_healthy_score(self, behavioral_db):
        """A user with no BehaviorPolicyLog entries → healthy score."""
        # No data seeded — empty DB means no signals
        # The observatory queries will return empty results
        result = await compute_health_score(behavioral_db, user_id=999)

        assert isinstance(result, RuntimeHealthScore)
        assert result.health_score >= 0.7
        assert result.recommendation_loops == []
        assert result.emotional_recurrence is None
        assert result.fatigue_cascade is None
        assert result.motivation_decay is None
