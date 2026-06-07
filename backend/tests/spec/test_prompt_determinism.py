"""Prompt compiler determinism tests.

Verify that the Prompt Compiler produces consistent, deterministic
output — same Spec always produces the same compiled prompts.
"""

from __future__ import annotations

import pytest

from app.spec.compiler.prompt_compiler import PromptCompiler
from app.spec.core.registry import SpecRegistry, reset_spec_registry


class TestPromptCompilerDeterminism:
    """Prompt Compiler must be deterministic: same Spec → same output."""

    def test_same_spec_same_prompt(self, registry: SpecRegistry):
        """Two compilations with same Spec should produce identical prompts."""
        compiler1 = PromptCompiler(registry)
        prompts1 = compiler1.compile_all()

        compiler2 = PromptCompiler(registry)
        prompts2 = compiler2.compile_all()

        for name in ["emotion_analysis", "recommendation_generation", "motivation_message"]:
            assert prompts1[name].template == prompts2[name].template, (
                f"Prompt '{name}' differs between compilations"
            )

    def test_all_steps_compiled(self, registry: SpecRegistry):
        """All three pipeline steps must have compiled prompts."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()

        assert "emotion_analysis" in prompts
        assert "recommendation_generation" in prompts
        assert "motivation_message" in prompts

    def test_required_variables_defined(self, registry: SpecRegistry):
        """Each compiled prompt must declare its required variables."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()

        assert "user_input" in prompts["emotion_analysis"].required_variables
        assert "emotion_analysis" in prompts["recommendation_generation"].required_variables
        assert "scenario" in prompts["recommendation_generation"].required_variables
        assert "emotion_analysis" in prompts["motivation_message"].required_variables
        assert "recommendations" in prompts["motivation_message"].required_variables

    def test_emotion_prompt_contains_taxonomy(self, registry: SpecRegistry):
        """Emotion analysis prompt must contain emotion labels from Spec."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()
        template = prompts["emotion_analysis"].template

        # Should contain emotion IDs from taxonomy
        for cat in registry.emotion_taxonomy.categories:
            assert cat.id in template, (
                f"Emotion '{cat.id}' not found in emotion_analysis prompt"
            )

    def test_recommendation_prompt_contains_activity_types(self, registry: SpecRegistry):
        """Recommendation prompt must contain activity types from Spec."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()
        template = prompts["recommendation_generation"].template

        for atype in registry.get_activity_types():
            assert atype in template, (
                f"Activity type '{atype}' not found in recommendation prompt"
            )

    def test_prompts_contain_tone_policy(self, registry: SpecRegistry):
        """All prompts must contain tone policy from AI Behavior Kernel."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()

        persona = registry.ai_behavior_kernel.tone_policy.persona
        for name, prompt in prompts.items():
            assert persona in prompt.template, (
                f"Persona not found in '{name}' prompt"
            )

    def test_prompts_contain_anti_manipulation(self, registry: SpecRegistry):
        """Recommendation and motivation prompts must contain anti-manipulation rules."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()

        for name in ["recommendation_generation", "motivation_message"]:
            template = prompts[name].template
            assert "反操控" in template or "反操控规则" in template, (
                f"Anti-manipulation block not found in '{name}' prompt"
            )

    def test_prompt_rendering_works(self, registry: SpecRegistry):
        """Compiled prompts must be renderable with variables."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()

        rendered = PromptCompiler.render(
            prompts["emotion_analysis"], user_input="今天好累"
        )
        assert "今天好累" in rendered
        assert "{{user_input}}" not in rendered  # Placeholder replaced

    def test_spec_hash_recorded(self, registry: SpecRegistry):
        """Each compiled prompt must record the Spec hash."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()

        for name, prompt in prompts.items():
            assert prompt.spec_hash, f"Prompt '{name}' has no spec_hash"
            assert len(prompt.spec_hash) == 64  # SHA-256 hex digest

    def test_no_raw_placeholders_remaining(self, registry: SpecRegistry):
        """Rendered prompts must have no unresolved {{placeholders}}."""
        compiler = PromptCompiler(registry)
        prompts = compiler.compile_all()

        render_vars = {
            "user_input": "test",
            "emotion_analysis": "{}",
            "scenario": "{}",
            "recommendations": "[]",
            "has_place_data": "false",
            "behavioral_context": "{}",
            "archetype": "default",
            "poi_context": "暂无具体地点数据",
        }

        for name, prompt in prompts.items():
            rendered = PromptCompiler.render(prompt, **render_vars)
            assert "{{" not in rendered, (
                f"Unresolved placeholder in rendered '{name}' prompt"
            )
