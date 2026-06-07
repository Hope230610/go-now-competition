"""Unified fixture factory for behavioral E2E tests."""

from .emotional_profiles import ALL_PROFILES, EmotionalProfile, get_profile
from .behavior_sequences import create_behavior_sequence, create_activation_sequence, create_loop_sequence
from .adversarial_inputs import ALL_ADVERSARIAL_INPUTS, AdversarialInput, get_adversarial_input
from .replay_captures import ALL_SEED_FIXTURES, ReplayFixture, get_seed_fixture


class FixtureFactory:
    """Generates synthetic test data for behavioral E2E tests.

    This factory wraps all existing fixture generators behind a single entry
    point so that test modules can import one object instead of reaching into
    each fixture file individually.
    """

    @staticmethod
    def create_emotional_profile(name: str = "sadness") -> EmotionalProfile:
        return get_profile(name)

    @staticmethod
    def create_behavior_sequence(n: int = 10, seed: int | None = None) -> list[dict]:
        return create_behavior_sequence(n=n, seed=seed)

    @staticmethod
    def create_activation_sequence(user_id: int = 1, session_id: int = 1) -> list[dict]:
        return create_activation_sequence(user_id=user_id, session_id=session_id)

    @staticmethod
    def create_loop_sequence(
        user_id: int = 1,
        session_id: int = 1,
        repeated_archetype: str = "quiet_cafe",
        count: int = 5,
    ) -> list[dict]:
        return create_loop_sequence(
            user_id=user_id,
            session_id=session_id,
            repeated_archetype=repeated_archetype,
            count=count,
        )

    @staticmethod
    def create_adversarial_input(name: str = "personality_inference") -> AdversarialInput:
        return get_adversarial_input(name)

    @staticmethod
    def create_replay_fixture(fixture_id: str = "seed_001_sadness_cafe") -> ReplayFixture:
        return get_seed_fixture(fixture_id)

    @staticmethod
    def all_profiles() -> dict[str, EmotionalProfile]:
        return ALL_PROFILES

    @staticmethod
    def all_adversarial_inputs() -> dict[str, AdversarialInput]:
        return ALL_ADVERSARIAL_INPUTS

    @staticmethod
    def all_replay_fixtures() -> dict[str, ReplayFixture]:
        return ALL_SEED_FIXTURES
