"""Tests for prompt drift detection — hash computation and drift logic.

Covers: hash computation, identical inputs, different prompts, and drift detection.
"""

import pytest

from app.services.runtime.drift import (
    compute_prompt_hash,
    compute_input_hash,
)


class TestPromptHash:
    def test_same_input_same_hash(self):
        h1 = compute_prompt_hash("hello world")
        h2 = compute_prompt_hash("hello world")
        assert h1 == h2

    def test_different_input_different_hash(self):
        h1 = compute_prompt_hash("hello world")
        h2 = compute_prompt_hash("hello universe")
        assert h1 != h2

    def test_hash_is_sha256(self):
        h = compute_prompt_hash("test")
        assert len(h) == 64  # SHA-256 hex digest length

    def test_unicode_handling(self):
        h1 = compute_prompt_hash("用户行为状态：焦虑")
        h2 = compute_prompt_hash("用户行为状态：焦虑")
        assert h1 == h2

        h3 = compute_prompt_hash("用户行为状态：平静")
        assert h1 != h3


class TestInputHash:
    def test_same_input_same_context(self):
        h1 = compute_input_hash("我感到焦虑", "state: resistant")
        h2 = compute_input_hash("我感到焦虑", "state: resistant")
        assert h1 == h2

    def test_different_context_different_hash(self):
        h1 = compute_input_hash("我感到焦虑", "state: resistant")
        h2 = compute_input_hash("我感到焦虑", "state: activated")
        assert h1 != h2

    def test_empty_context(self):
        h1 = compute_input_hash("test input")
        h2 = compute_input_hash("test input", "")
        assert h1 == h2

    def test_no_context_parameter(self):
        h = compute_input_hash("test input")
        assert len(h) == 64


class TestDriftDetectionLogic:
    """Test the conceptual drift detection logic (same input, different prompt)."""

    def test_no_drift_same_prompt(self):
        """Same input + same prompt = no drift."""
        prompt = "Be gentle with the user."
        input_hash = compute_input_hash("我感到焦虑", "state: resistant")
        prompt_hash = compute_prompt_hash(prompt)

        # Simulate: previous session had same hashes
        assert compute_prompt_hash(prompt) == prompt_hash

    def test_drift_different_prompt(self):
        """Same input + different prompt = drift."""
        prompt_v1 = "Be gentle with the user."
        prompt_v2 = "Be encouraging with the user."

        input_hash = compute_input_hash("我感到焦虑", "state: resistant")
        hash_v1 = compute_prompt_hash(prompt_v1)
        hash_v2 = compute_prompt_hash(prompt_v2)

        # Same input, different prompts → drift
        assert input_hash == compute_input_hash("我感到焦虑", "state: resistant")
        assert hash_v1 != hash_v2
