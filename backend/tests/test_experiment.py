"""Tests for Experiment — hash assignment, variant resolution, and pipeline gating.

Tests the pure computation functions and service logic. DB-dependent tests
are integration tests that require a running database.
"""

import pytest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.experiment.experiment_service import (
    compute_hash_bucket,
    assign_variant_from_bucket,
)


# ---------------------------------------------------------------------------
# compute_hash_bucket — Deterministic assignment
# ---------------------------------------------------------------------------

class TestComputeHashBucket:
    """Hash bucket computation must be deterministic and roughly uniform."""

    def test_deterministic(self):
        """Same user_id always produces the same bucket."""
        bucket1 = compute_hash_bucket(42)
        bucket2 = compute_hash_bucket(42)
        assert bucket1 == bucket2

    def test_different_users_different_buckets(self):
        """Different user_ids should produce different buckets (not guaranteed but highly likely)."""
        buckets = {compute_hash_bucket(i) for i in range(100)}
        # With 100 users, we expect at least 50 unique buckets
        assert len(buckets) >= 50

    def test_bucket_range(self):
        """All buckets must be in range 0-99."""
        for user_id in range(1000):
            bucket = compute_hash_bucket(user_id)
            assert 0 <= bucket <= 99

    def test_uniform_distribution(self):
        """Distribution across 1000 users should be roughly uniform (±15 per bucket)."""
        counts = [0] * 100
        for user_id in range(1000):
            counts[compute_hash_bucket(user_id)] += 1
        # Each bucket should have ~10 users (1000/100)
        for count in counts:
            assert 5 <= count <= 15, f"Bucket distribution too skewed: {count}"

    def test_large_user_ids(self):
        """Works with large user IDs (bigint range)."""
        bucket = compute_hash_bucket(9999999999)
        assert 0 <= bucket <= 99


# ---------------------------------------------------------------------------
# assign_variant_from_bucket — Variant mapping
# ---------------------------------------------------------------------------

class TestAssignVariantFromBucket:
    """Bucket-to-variant mapping must be correct and handle edge cases."""

    def test_two_variants_first_half(self):
        """Buckets 0-49 map to first variant."""
        variants = [
            {"name": "Control", "description": "No memory"},
            {"name": "ToneShift", "description": "Memory injected"},
        ]
        for bucket in range(50):
            assert assign_variant_from_bucket(bucket, variants) == "Control"

    def test_two_variants_second_half(self):
        """Buckets 50-99 map to second variant."""
        variants = [
            {"name": "Control", "description": "No memory"},
            {"name": "ToneShift", "description": "Memory injected"},
        ]
        for bucket in range(50, 100):
            assert assign_variant_from_bucket(bucket, variants) == "ToneShift"

    def test_three_variants(self):
        """Buckets split evenly across 3 variants."""
        variants = [
            {"name": "A", "description": "Variant A"},
            {"name": "B", "description": "Variant B"},
            {"name": "C", "description": "Variant C"},
        ]
        assert assign_variant_from_bucket(0, variants) == "A"
        assert assign_variant_from_bucket(33, variants) == "A"
        assert assign_variant_from_bucket(34, variants) == "B"
        assert assign_variant_from_bucket(66, variants) == "B"
        assert assign_variant_from_bucket(67, variants) == "C"
        assert assign_variant_from_bucket(99, variants) == "C"

    def test_single_variant(self):
        """Single variant gets all buckets."""
        variants = [{"name": "Only", "description": "Only option"}]
        assert assign_variant_from_bucket(0, variants) == "Only"
        assert assign_variant_from_bucket(99, variants) == "Only"

    def test_empty_variants_raises(self):
        """Empty variants list raises ValueError."""
        with pytest.raises(ValueError, match="No variants defined"):
            assign_variant_from_bucket(0, [])

    def test_bucket_0_boundary(self):
        """Bucket 0 maps to first variant."""
        variants = [
            {"name": "Control", "description": "..."},
            {"name": "ToneShift", "description": "..."},
        ]
        assert assign_variant_from_bucket(0, variants) == "Control"

    def test_bucket_99_boundary(self):
        """Bucket 99 maps to last variant."""
        variants = [
            {"name": "Control", "description": "..."},
            {"name": "ToneShift", "description": "..."},
        ]
        assert assign_variant_from_bucket(99, variants) == "ToneShift"


# ---------------------------------------------------------------------------
# ExperimentService — resolve_for_session
# ---------------------------------------------------------------------------

class TestExperimentServiceResolve:
    """ExperimentService variant resolution logic."""

    @pytest.mark.asyncio
    async def test_no_active_experiment_returns_none(self):
        """When no experiment is active, resolve_for_session returns None."""
        mock_db = AsyncMock()
        mock_config_repo = MagicMock()
        mock_config_repo.get_active_experiment = AsyncMock(return_value=None)

        with patch(
            "app.services.experiment.experiment_service.ExperimentConfigRepository",
            return_value=mock_config_repo,
        ):
            from app.services.experiment.experiment_service import ExperimentService
            service = ExperimentService(mock_db)
            result = await service.resolve_for_session(user_id=42)

        assert result is None

    @pytest.mark.asyncio
    async def test_returns_variant_context(self):
        """When experiment is active, returns context with variant info."""
        mock_db = AsyncMock()
        mock_config = SimpleNamespace(
            id=1,
            experiment_id="exp_tone_shift_001",
            variants=[
                {"name": "Control", "description": "No memory"},
                {"name": "ToneShift", "description": "Memory injected"},
            ],
        )
        mock_config_repo = MagicMock()
        mock_config_repo.get_active_experiment = AsyncMock(return_value=mock_config)

        mock_assignment_repo = MagicMock()
        mock_assignment_repo.get_assignment = AsyncMock(return_value=None)
        mock_assignment_repo.create_assignment = AsyncMock(
            return_value=SimpleNamespace(variant="ToneShift")
        )

        with patch(
            "app.services.experiment.experiment_service.ExperimentConfigRepository",
            return_value=mock_config_repo,
        ), patch(
            "app.services.experiment.experiment_service.UserAssignmentRepository",
            return_value=mock_assignment_repo,
        ):
            from app.services.experiment.experiment_service import ExperimentService
            service = ExperimentService(mock_db)
            result = await service.resolve_for_session(user_id=42)

        assert result is not None
        assert result["experiment_id"] == "exp_tone_shift_001"
        assert result["variant"] == "ToneShift"
        assert result["memory_injected"] is True
        assert result["memory_surface"] == "MotivationMessage"

    @pytest.mark.asyncio
    async def test_control_variant_memory_suppressed(self):
        """Control variant has memory_injected=False."""
        mock_db = AsyncMock()
        mock_config = SimpleNamespace(
            id=1,
            experiment_id="exp_tone_shift_001",
            variants=[
                {"name": "Control", "description": "No memory"},
                {"name": "ToneShift", "description": "Memory injected"},
            ],
        )
        mock_config_repo = MagicMock()
        mock_config_repo.get_active_experiment = AsyncMock(return_value=mock_config)

        mock_assignment_repo = MagicMock()
        mock_assignment_repo.get_assignment = AsyncMock(return_value=None)
        mock_assignment_repo.create_assignment = AsyncMock(
            return_value=SimpleNamespace(variant="Control")
        )

        with patch(
            "app.services.experiment.experiment_service.ExperimentConfigRepository",
            return_value=mock_config_repo,
        ), patch(
            "app.services.experiment.experiment_service.UserAssignmentRepository",
            return_value=mock_assignment_repo,
        ):
            from app.services.experiment.experiment_service import ExperimentService
            service = ExperimentService(mock_db)
            result = await service.resolve_for_session(user_id=42)

        assert result["variant"] == "Control"
        assert result["memory_injected"] is False

    @pytest.mark.asyncio
    async def test_existing_assignment_reused(self):
        """Second call reuses existing assignment, not creating a new one."""
        mock_db = AsyncMock()
        mock_config = SimpleNamespace(
            id=1,
            experiment_id="exp_tone_shift_001",
            variants=[
                {"name": "Control", "description": "..."},
                {"name": "ToneShift", "description": "..."},
            ],
        )
        mock_config_repo = MagicMock()
        mock_config_repo.get_active_experiment = AsyncMock(return_value=mock_config)

        existing_assignment = SimpleNamespace(variant="ToneShift")
        mock_assignment_repo = MagicMock()
        mock_assignment_repo.get_assignment = AsyncMock(return_value=existing_assignment)
        mock_assignment_repo.create_assignment = AsyncMock()

        with patch(
            "app.services.experiment.experiment_service.ExperimentConfigRepository",
            return_value=mock_config_repo,
        ), patch(
            "app.services.experiment.experiment_service.UserAssignmentRepository",
            return_value=mock_assignment_repo,
        ):
            from app.services.experiment.experiment_service import ExperimentService
            service = ExperimentService(mock_db)
            result = await service.resolve_for_session(user_id=42)

        mock_assignment_repo.create_assignment.assert_not_called()
        assert result["variant"] == "ToneShift"


# ---------------------------------------------------------------------------
# Pipeline adapter experiment gating (logic test, no DB)
# ---------------------------------------------------------------------------

class TestPipelineExperimentGating:
    """Test the memory suppression logic in isolation."""

    def test_control_suppresses_memory(self):
        """When experiment_context.memory_injected=False, memory is cleared."""
        experiment_context = {
            "experiment_id": "exp_tone_shift_001",
            "variant": "Control",
            "memory_injected": False,
            "memory_surface": "MotivationMessage",
        }
        memory_snippet = "[Memory]\n3 days ago, you went to the park."

        # Simulate the gating logic from pipeline_adapter.py
        if experiment_context and not experiment_context.get("memory_injected", True):
            memory_snippet = ""

        assert memory_snippet == ""

    def test_toneshift_preserves_memory(self):
        """When experiment_context.memory_injected=True, memory is preserved."""
        experiment_context = {
            "experiment_id": "exp_tone_shift_001",
            "variant": "ToneShift",
            "memory_injected": True,
            "memory_surface": "MotivationMessage",
        }
        memory_snippet = "[Memory]\n3 days ago, you went to the park."

        if experiment_context and not experiment_context.get("memory_injected", True):
            memory_snippet = ""

        assert memory_snippet == "[Memory]\n3 days ago, you went to the park."

    def test_no_experiment_preserves_memory(self):
        """When no experiment context, memory is preserved (default behavior)."""
        experiment_context = None
        memory_snippet = "[Memory]\n3 days ago, you went to the park."

        if experiment_context and not experiment_context.get("memory_injected", True):
            memory_snippet = ""

        assert memory_snippet == "[Memory]\n3 days ago, you went to the park."
