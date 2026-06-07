"""Spec Registry and YAML loading tests.

Verify that the Spec Registry correctly loads and validates
all YAML spec files.
"""

from __future__ import annotations

import pytest

from app.spec.core.registry import SpecRegistry, reset_spec_registry


class TestSpecRegistryLoading:
    """Spec Registry must load all YAML files correctly."""

    def test_registry_loads_successfully(self):
        """Registry should load without errors."""
        registry = reset_spec_registry()
        assert registry.is_loaded

    def test_emotion_taxonomy_loaded(self, registry: SpecRegistry):
        """Emotion taxonomy should have categories."""
        assert len(registry.emotion_taxonomy.categories) > 0

    def test_emotion_ids_available(self, registry: SpecRegistry):
        """get_emotion_ids() should return valid IDs."""
        ids = registry.get_emotion_ids()
        assert "fatigue" in ids
        assert "stress" in ids
        assert "boredom" in ids
        assert "sadness" in ids
        assert "excitement" in ids
        assert "loneliness" in ids
        assert "restlessness" in ids

    def test_emotion_labels_available(self, registry: SpecRegistry):
        """get_emotion_labels() should return labels for each emotion."""
        labels = registry.get_emotion_labels()
        assert "fatigue" in labels
        assert len(labels["fatigue"]) >= 3

    def test_scenario_rules_loaded(self, registry: SpecRegistry):
        """Scenario rules should have types and mappings."""
        assert len(registry.scenario_rules.types) > 0
        assert len(registry.scenario_rules.emotion_scenario_mapping) > 0

    def test_scenario_types_have_places(self, registry: SpecRegistry):
        """Each scenario type should have example places."""
        for st in registry.scenario_rules.types:
            assert len(st.places) >= 1, f"Scenario '{st.id}' has no places"

    def test_time_rules_loaded(self, registry: SpecRegistry):
        """Time rules should be loaded."""
        time_rules = registry.get_time_rules()
        assert "morning" in time_rules
        assert "afternoon" in time_rules
        assert "evening" in time_rules
        assert "night" in time_rules

    def test_recommendation_rules_loaded(self, registry: SpecRegistry):
        """Recommendation rules should have constraints and types."""
        c = registry.get_recommendation_constraints()
        assert c.max_items == 3
        assert c.min_items == 1
        assert len(c.required_fields) >= 5

    def test_activity_types_loaded(self, registry: SpecRegistry):
        """Activity types should be loaded."""
        types = registry.get_activity_types()
        assert len(types) >= 8
        assert "咖啡" in types
        assert "户外" in types

    def test_ai_behavior_kernel_loaded(self, registry: SpecRegistry):
        """AI Behavior Kernel should be loaded."""
        kernel = registry.ai_behavior_kernel
        assert len(kernel.tone_policy.required) > 0
        assert len(kernel.tone_policy.forbidden) > 0
        assert kernel.tone_policy.persona

    def test_forbidden_phrases_loaded(self, registry: SpecRegistry):
        """Forbidden phrases should be loaded."""
        phrases = registry.get_forbidden_phrases()
        assert len(phrases) > 0
        assert "preachy" in phrases or "cheesy" in phrases

    def test_anti_manipulation_rules_loaded(self, registry: SpecRegistry):
        """Anti-manipulation rules should be loaded."""
        rules = registry.get_anti_manipulation_patterns()
        assert len(rules) >= 3
        rule_ids = [r.id for r in rules]
        assert "NO_FEAR" in rule_ids
        assert "NO_EXAGGERATION" in rule_ids

    def test_spec_hashes_recorded(self, registry: SpecRegistry):
        """Spec file hashes should be recorded."""
        hashes = registry.get_all_hashes()
        assert len(hashes) >= 4  # At least 4 spec files
        for name, hash_val in hashes.items():
            assert len(hash_val) == 64  # SHA-256

    def test_intensity_range_for_emotions(self, registry: SpecRegistry):
        """Each emotion should have a valid intensity range."""
        for cat in registry.emotion_taxonomy.categories:
            min_i, max_i = cat.intensity_range
            assert min_i >= 1
            assert max_i <= 10
            assert min_i <= max_i

    def test_emotion_scenario_mapping_complete(self, registry: SpecRegistry):
        """Every emotion should have a scenario mapping."""
        mapping = registry.get_emotion_scenario_mapping()
        for cat in registry.emotion_taxonomy.categories:
            assert cat.id in mapping, f"No scenario mapping for '{cat.id}'"
            assert len(mapping[cat.id]) >= 1
