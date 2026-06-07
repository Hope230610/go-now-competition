"""Cognitive Architecture Tests

Tests for the emotion cognitive architecture including:
- CognitiveResolver
- Intervention strategy selection
- Recommendation constraints generation
- Determinism
- Explainability
"""

from __future__ import annotations

import pytest

from app.spec.compiler.schema_compiler import (
    CognitiveAttributes,
    CognitiveResolution,
    PsychologicalNeed,
    BehaviorTendency,
    InterventionStrategy,
    RecommendationConstraints,
)
from app.spec.core.registry import SpecRegistry, get_spec_registry
from app.spec.runtime.cognitive_resolver import CognitiveResolver


@pytest.fixture
def registry() -> SpecRegistry:
    """Get the spec registry singleton."""
    return get_spec_registry()


@pytest.fixture
def resolver(registry: SpecRegistry) -> CognitiveResolver:
    """Create a CognitiveResolver instance."""
    return CognitiveResolver(registry)


class TestCognitiveResolver:
    """Test the cognitive resolver core functionality."""

    def test_resolve_returns_cognitive_resolution(
        self, resolver: CognitiveResolver
    ) -> None:
        """resolve() should return a CognitiveResolution object."""
        resolution = resolver.resolve("fatigue", intensity=7)

        assert isinstance(resolution, CognitiveResolution)
        assert resolution.cognitive_attributes is not None
        assert resolution.psychological_need is not None
        assert resolution.behavior_tendency is not None
        assert resolution.intervention_strategy is not None
        assert resolution.recommendation_constraints is not None

    def test_fatigue_low_energy(self, resolver: CognitiveResolver) -> None:
        """Fatigue should map to low energy state."""
        resolution = resolver.resolve("fatigue", intensity=7)

        assert resolution.cognitive_attributes.energy_level == "low"
        assert resolution.cognitive_attributes.recovery_need in ["high", "critical"]
        assert resolution.psychological_need.primary == "recovery"
        assert resolution.intervention_strategy.strategy_id == "low_pressure_activation"

    def test_excitement_high_energy(self, resolver: CognitiveResolver) -> None:
        """Excitement should map to high energy state."""
        resolution = resolver.resolve("excitement", intensity=7)

        assert resolution.cognitive_attributes.energy_level == "vibrant"
        assert resolution.cognitive_attributes.stimulation_tolerance == "high"
        # Excitement has high social_tolerance (high), so connection is primary
        assert resolution.psychological_need.primary == "connection"
        assert resolution.intervention_strategy.strategy_id == "social_connection"

    def test_boredom_high_stimulation(self, resolver: CognitiveResolver) -> None:
        """Boredom should have high stimulation tolerance."""
        resolution = resolver.resolve("boredom", intensity=5)

        assert resolution.cognitive_attributes.stimulation_tolerance == "high"
        assert resolution.cognitive_attributes.energy_level == "moderate"
        assert resolution.behavior_tendency.type == "seeking"

    def test_loneliness_social_craving(self, resolver: CognitiveResolver) -> None:
        """Loneliness should have social craving."""
        resolution = resolver.resolve("loneliness", intensity=6)

        assert resolution.cognitive_attributes.social_tolerance == "craving"
        assert resolution.psychological_need.primary == "connection"
        assert resolution.intervention_strategy.strategy_id == "social_connection"

    def test_stress_moderate_energy(self, resolver: CognitiveResolver) -> None:
        """Stress should map to moderate energy with moderate recovery need."""
        resolution = resolver.resolve("stress", intensity=5)

        assert resolution.cognitive_attributes.energy_level == "moderate"
        assert resolution.cognitive_attributes.recovery_need == "moderate"
        # Stress has moderate recovery need (not high), so action is primary
        assert resolution.psychological_need.primary == "action"


class TestIntensityAdjustments:
    """Test intensity-based adjustments to cognitive attributes."""

    def test_high_intensity_decreases_energy(self, resolver: CognitiveResolver) -> None:
        """High intensity (>=8) should decrease energy level."""
        r_low = resolver.resolve("boredom", intensity=5)
        r_high = resolver.resolve("boredom", intensity=9)

        # High intensity should lower energy
        assert ENERGY_ORDERING.index(r_high.cognitive_attributes.energy_level) <= \
               ENERGY_ORDERING.index(r_low.cognitive_attributes.energy_level)

    def test_high_intensity_increases_recovery_need(
        self, resolver: CognitiveResolver
    ) -> None:
        """High intensity (>=8) should increase recovery need."""
        r_low = resolver.resolve("boredom", intensity=5)
        r_high = resolver.resolve("boredom", intensity=9)

        assert RECOVERY_ORDERING.index(r_high.cognitive_attributes.recovery_need) >= \
               RECOVERY_ORDERING.index(r_low.cognitive_attributes.recovery_need)

    def test_low_intensity_increases_energy(self, resolver: CognitiveResolver) -> None:
        """Low intensity (<=3) should increase energy level."""
        r_low = resolver.resolve("fatigue", intensity=2)
        r_high = resolver.resolve("fatigue", intensity=7)

        assert ENERGY_ORDERING.index(r_low.cognitive_attributes.energy_level) >= \
               ENERGY_ORDERING.index(r_high.cognitive_attributes.energy_level)


class TestDeterminism:
    """Test that cognitive resolution is deterministic."""

    def test_same_input_same_output(self, resolver: CognitiveResolver) -> None:
        """Same input should produce identical output."""
        r1 = resolver.resolve("stress", intensity=6)
        r2 = resolver.resolve("stress", intensity=6)

        assert r1.cognitive_attributes == r2.cognitive_attributes
        assert r1.psychological_need == r2.psychological_need
        assert r1.behavior_tendency == r2.behavior_tendency
        assert r1.intervention_strategy == r2.intervention_strategy
        assert r1.recommendation_constraints == r2.recommendation_constraints

    def test_different_intensity_different_output(
        self, resolver: CognitiveResolver
    ) -> None:
        """Different intensity should produce different output."""
        r1 = resolver.resolve("fatigue", intensity=3)
        r2 = resolver.resolve("fatigue", intensity=9)

        # At least one attribute should differ
        assert (r1.cognitive_attributes.energy_level !=
                r2.cognitive_attributes.energy_level or
                r1.cognitive_attributes.recovery_need !=
                r2.cognitive_attributes.recovery_need)


class TestInterventionStrategy:
    """Test intervention strategy selection logic."""

    def test_low_recovery_needs_low_pressure(
        self, resolver: CognitiveResolver
    ) -> None:
        """High recovery need should select low_pressure_activation."""
        resolution = resolver.resolve("fatigue", intensity=9)

        assert resolution.intervention_strategy.strategy_id == "low_pressure_activation"
        assert resolution.intervention_strategy.constraints["max_decision_points"] == 1

    def test_high_social_needs_connection(self, resolver: CognitiveResolver) -> None:
        """High social tolerance should select social_connection."""
        resolution = resolver.resolve("loneliness", intensity=6)

        assert resolution.intervention_strategy.strategy_id == "social_connection"
        assert resolution.intervention_strategy.constraints["social_interaction_level"] == "high"

    def test_high_energy_exploration(self, resolver: CognitiveResolver) -> None:
        """High energy + high stimulation should select exploration_push."""
        # Use boredom which has high stimulation but moderate social tolerance
        resolution = resolver.resolve("boredom", intensity=5)

        assert resolution.intervention_strategy.strategy_id == "exploration_push"
        assert resolution.intervention_strategy.constraints["allows_adventure"] is True


class TestRecommendationConstraints:
    """Test recommendation constraints generation."""

    def test_low_energy_limits_duration(self, resolver: CognitiveResolver) -> None:
        """Low energy should limit activity duration."""
        resolution = resolver.resolve("fatigue", intensity=8)

        assert resolution.recommendation_constraints.max_duration_minutes <= 60

    def test_low_decision_tolerance_limits_decisions(
        self, resolver: CognitiveResolver
    ) -> None:
        """Low decision tolerance should limit decision points."""
        resolution = resolver.resolve("fatigue", intensity=8)

        assert resolution.recommendation_constraints.max_decision_points == 1

    def test_high_stimulation_allows_variety(self, resolver: CognitiveResolver) -> None:
        """High stimulation tolerance should allow more activity types."""
        # Use boredom which has high stimulation tolerance
        resolution = resolver.resolve("boredom", intensity=5)

        assert "adventure" in resolution.recommendation_constraints.allowed_activity_types


# Import for intensity ordering
from app.spec.runtime.cognitive_resolver import ENERGY_ORDERING, RECOVERY_ORDERING