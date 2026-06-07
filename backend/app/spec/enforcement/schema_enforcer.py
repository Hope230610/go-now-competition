"""Schema Enforcer — Runtime Pydantic validation of all AI outputs.

Central enforcement point that validates raw AI output against
Spec-defined Pydantic schemas before passing downstream.
"""

from __future__ import annotations

import json
from typing import Any

from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationOutput,
    ScenarioOutput,
    get_step_schema,
)


class SchemaEnforcementError(Exception):
    """Raised when AI output fails schema validation."""

    def __init__(self, step: str, errors: list[str]) -> None:
        self.step = step
        self.errors = errors
        super().__init__(f"Schema enforcement failed for '{step}': {errors}")


class SchemaEnforcer:
    """Validates AI outputs against Spec-defined Pydantic schemas.

    All AI output must pass through this enforcer before reaching
    the service layer.
    """

    def enforce(self, step: str, raw_output: str | dict[str, Any]) -> Any:
        """Validate and parse AI output for a given pipeline step.

        Args:
            step: Pipeline step name (e.g., "emotion_analysis")
            raw_output: Raw AI output (JSON string or dict)

        Returns:
            Validated Pydantic model instance

        Raises:
            SchemaEnforcementError if validation fails
        """
        schema_class = get_step_schema(step)
        if schema_class is None:
            raise SchemaEnforcementError(
                step, [f"No schema defined for step '{step}'"]
            )

        # Parse JSON if string
        data = self._parse_json(raw_output)

        # Filter to allowed fields only (strip extras)
        allowed_fields = schema_class.model_fields.keys()
        filtered = {k: v for k, v in data.items() if k in allowed_fields}

        # Inject schema_version if missing
        if "schema_version" in allowed_fields and "schema_version" not in filtered:
            filtered["schema_version"] = "v1"

        # Validate
        try:
            validated = schema_class.model_validate(filtered)
        except Exception as e:
            raise SchemaEnforcementError(step, [str(e)])

        return validated

    def _parse_json(self, raw: str | dict[str, Any]) -> dict[str, Any]:
        """Parse JSON string or pass through dict."""
        if isinstance(raw, dict):
            return raw

        if not isinstance(raw, str):
            raise SchemaEnforcementError(
                "parse", [f"Expected str or dict, got {type(raw).__name__}"]
            )

        # Try direct parse
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass

        # Try JSON repair for common LLM output issues
        repaired = self._repair_json(raw)
        if repaired is not None:
            try:
                return json.loads(repaired)
            except json.JSONDecodeError:
                pass

        # Try to extract JSON from markdown code blocks
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            # Remove markdown wrapper
            lines = cleaned.split("\n")
            json_lines = []
            in_block = False
            for line in lines:
                if line.strip().startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.strip() == "```" and in_block:
                    break
                elif in_block:
                    json_lines.append(line)
            cleaned = "\n".join(json_lines)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise SchemaEnforcementError(
                "parse", [f"Invalid JSON: {e}"]
            )

    def _repair_json(self, raw: str) -> str | None:
        """Attempt to repair common LLM JSON output issues.

        Handles: trailing commas, single quotes, unquoted keys.
        Returns repaired string or None if no repairs were applicable.
        """
        import re

        cleaned = raw.strip()

        # Remove markdown code block wrapper if present
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            json_lines = []
            in_block = False
            for line in lines:
                if line.strip().startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.strip() == "```" and in_block:
                    break
                elif in_block:
                    json_lines.append(line)
            cleaned = "\n".join(json_lines)

        if not cleaned:
            return None

        original = cleaned

        # Fix trailing commas before } or ]
        cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)

        # Fix single quotes used as string delimiters (but not apostrophes)
        # Only do this if the string doesn't contain double quotes at all
        if '"' not in cleaned:
            cleaned = cleaned.replace("'", '"')

        # If repairs were made, return the repaired string
        if cleaned != original:
            return cleaned

        return None


# Module-level singleton
_enforcer: SchemaEnforcer | None = None


def get_schema_enforcer() -> SchemaEnforcer:
    """Get or create the global SchemaEnforcer singleton."""
    global _enforcer
    if _enforcer is None:
        _enforcer = SchemaEnforcer()
    return _enforcer
