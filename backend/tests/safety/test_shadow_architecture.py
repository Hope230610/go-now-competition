"""Shadow Architecture Runtime Blindness Tests.

Verifies that the operational pipeline remains structurally unaware
of behavioral signature metadata. This is the core safety precondition
for 6C-B: if adding shadow files changes pipeline behavior, isolation
is fake.
"""

from __future__ import annotations

import yaml

import pytest

from app.spec.core.registry import SpecRegistry, reset_spec_registry


@pytest.fixture(scope="module")
def registry() -> SpecRegistry:
    """Load the Spec Registry once for this test module."""
    return reset_spec_registry()


class TestRuntimeBlindness:
    """SpecRegistry must NOT load shadow files."""

    def test_registry_does_not_load_manifest(self, registry: SpecRegistry):
        """archetype_manifest.yaml must not be loaded by SpecRegistry."""
        hashes = registry.get_all_hashes()
        assert "archetype_manifest.yaml" not in hashes

    def test_registry_does_not_load_signatures(self, registry: SpecRegistry):
        """archetype_behavioral_signatures.yaml must not be loaded by SpecRegistry."""
        hashes = registry.get_all_hashes()
        assert "archetype_behavioral_signatures.yaml" not in hashes

    def test_space_archetypes_unchanged_by_shadow_files(self):
        """SpaceArchetypesSpec must parse identically regardless of shadow files."""
        from pathlib import Path
        from pydantic import BaseModel

        spec_dir = Path(__file__).resolve().parent.parent.parent / "app" / "spec" / "emotion_space"
        archetypes_path = spec_dir / "space_archetypes.yaml"

        data = yaml.safe_load(archetypes_path.read_text(encoding="utf-8"))

        # Must have exactly the known fields per archetype
        for arch_id, arch_data in data.get("archetypes", {}).items():
            assert "name_zh" in arch_data
            assert "dimensions" in arch_data
            assert "tags" in arch_data
            # Must NOT have behavioral_signature (inline contamination check)
            assert "behavioral_signature" not in arch_data
            assert "safety_profile" not in arch_data


class TestShadowCorrelatorIsolation:
    """ShadowCorrelator must not import from Plane A modules."""

    def test_correlator_no_runtime_imports(self):
        """shadow_correlator.py must not import from spec/runtime/ or spec/compiler/."""
        from pathlib import Path
        correlator_path = Path(__file__).resolve().parent.parent.parent / "app" / "spec" / "safety" / "shadow_correlator.py"
        content = correlator_path.read_text(encoding="utf-8")

        forbidden = ["spec.runtime", "spec.compiler", "spec.core"]
        for module in forbidden:
            assert module not in content, f"shadow_correlator imports {module}"

    def test_correlator_loads_manifest(self):
        """ShadowCorrelator should successfully load manifest and build index."""
        from app.spec.safety.shadow_correlator import ShadowCorrelator

        correlator = ShadowCorrelator()
        index = correlator.load_index()

        assert len(index.manifest_ids) == 6
        assert "quiet_cafe" in index.manifest_ids
        assert len(index.signatures) == 6

    def test_correlator_records_selection(self):
        """ShadowCorrelator should record selections with annotations."""
        from app.spec.safety.shadow_correlator import ShadowCorrelator

        correlator = ShadowCorrelator()
        correlator.load_index()

        record = correlator.record_selection(
            archetype_id="quiet_cafe",
            cognitive_snapshot={"energy_level": "depleted"},
        )

        assert record.archetype_id == "quiet_cafe"
        assert record.annotation is not None
        assert "environmental_texture" in record.annotation
        assert record.outcome is None

    def test_correlator_records_outcome(self):
        """ShadowCorrelator should record outcomes on existing records."""
        from app.spec.safety.shadow_correlator import ShadowCorrelator

        correlator = ShadowCorrelator()
        correlator.load_index()

        record = correlator.record_selection(
            archetype_id="social_hub",
            cognitive_snapshot={"energy_level": "moderate"},
        )

        success = correlator.record_outcome(record.record_id, "accepted")
        assert success is True

        correlations = correlator.get_correlations()
        assert len(correlations) == 1
        assert correlations[0].outcome == "accepted"

    def test_correlator_stats(self):
        """ShadowCorrelator stats should reflect recorded data."""
        from app.spec.safety.shadow_correlator import ShadowCorrelator

        correlator = ShadowCorrelator()
        correlator.load_index()

        correlator.record_selection("quiet_cafe", {"energy": "low"})
        correlator.record_selection("quiet_cafe", {"energy": "depleted"})
        correlator.record_selection("social_hub", {"energy": "high"})

        stats = correlator.get_stats()
        assert stats["total_records"] == 3
        assert stats["archetype_distribution"]["quiet_cafe"] == 2
        assert stats["archetype_distribution"]["social_hub"] == 1
        assert stats["annotation_coverage"] == 3
        assert stats["annotation_coverage_rate"] == 1.0


class TestVocabularyContract:
    """Shadow files must contain only interpretive vocabulary."""

    FORBIDDEN_TERMS = [
        "risk", "severity", "threshold", "contraindicated",
        "suitable_for", "safety_profile", "behavioral_safety",
    ]

    def test_signatures_no_forbidden_vocabulary(self):
        """archetype_behavioral_signatures.yaml must not contain forbidden terms."""
        from pathlib import Path

        sig_path = Path(__file__).resolve().parent.parent.parent / "app" / "spec" / "emotion_space" / "archetype_behavioral_signatures.yaml"
        data = yaml.safe_load(sig_path.read_text(encoding="utf-8"))
        content_str = str(data)

        for term in self.FORBIDDEN_TERMS:
            assert term not in content_str, f"Forbidden term '{term}' found in behavioral signatures"

    def test_all_archetypes_have_observational_marking(self):
        """Every signature must have observation_only: true."""
        from pathlib import Path

        sig_path = Path(__file__).resolve().parent.parent.parent / "app" / "spec" / "emotion_space" / "archetype_behavioral_signatures.yaml"
        data = yaml.safe_load(sig_path.read_text(encoding="utf-8"))

        assert data.get("observation_only") is True

        for arch_id, sig in data.get("signatures", {}).items():
            assert sig.get("observation_only") is True, f"{arch_id} missing observation_only: true"

    def test_signature_required_fields(self):
        """Every signature must have the four interpretive field groups."""
        from pathlib import Path

        sig_path = Path(__file__).resolve().parent.parent.parent / "app" / "spec" / "emotion_space" / "archetype_behavioral_signatures.yaml"
        data = yaml.safe_load(sig_path.read_text(encoding="utf-8"))

        required_fields = [
            "environmental_texture",
            "experiential_affordances",
            "observed_behavioral_patterns",
            "temporal_characteristics",
        ]

        for arch_id, sig in data.get("signatures", {}).items():
            for field in required_fields:
                assert field in sig, f"{arch_id} missing required field: {field}"
                assert isinstance(sig[field], list), f"{arch_id}.{field} must be a list"
                assert len(sig[field]) > 0, f"{arch_id}.{field} must not be empty"
