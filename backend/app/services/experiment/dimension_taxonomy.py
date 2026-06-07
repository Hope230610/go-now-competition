"""Intervention dimension taxonomy — fixed enumeration of behavioral experiment dimensions.

Each dimension represents a behavioral variable that experiments may operate on.
Dimensions are code-level fixed in v1 — not database-configurable.
"""

from __future__ import annotations

from enum import StrEnum


class InterventionDimension(StrEnum):
    """Fixed enumeration of intervention dimensions for behavioral experiments."""

    EMPATHY_INTENSITY = "EMPATHY_INTENSITY"
    ACTION_PRESSURE = "ACTION_PRESSURE"
    INFO_DENSITY = "INFO_DENSITY"
    LOCATION_OPTION_COUNT = "LOCATION_OPTION_COUNT"
    MEMORY_INJECTION = "MEMORY_INJECTION"
    EXPLANATION_STYLE = "EXPLANATION_STYLE"
    UNDERSTOODNESS_STYLE = "UNDERSTOODNESS_STYLE"


# Allowed variant values per dimension.
# Each dimension maps to a set of valid string values.
DIMENSION_VARIANT_VALUES: dict[InterventionDimension, set[str]] = {
    InterventionDimension.EMPATHY_INTENSITY: {"low", "standard", "high"},
    InterventionDimension.ACTION_PRESSURE: {"minimal", "standard", "elevated"},
    InterventionDimension.INFO_DENSITY: {"minimal", "standard", "rich"},
    InterventionDimension.LOCATION_OPTION_COUNT: {"one", "three", "five"},
    InterventionDimension.MEMORY_INJECTION: {"disabled", "enabled"},
    InterventionDimension.EXPLANATION_STYLE: {"brief", "detailed", "reasoning"},
    InterventionDimension.UNDERSTOODNESS_STYLE: {"direct", "reflected", "mirrored"},
}

# Parameter overrides that each dimension variant should specify.
# Maps to InterventionProfile fields.
DIMENSION_PARAMETER_TEMPLATE: dict[InterventionDimension, list[str]] = {
    InterventionDimension.EMPATHY_INTENSITY: ["empathy_weight"],
    InterventionDimension.ACTION_PRESSURE: ["action_weight"],
    InterventionDimension.INFO_DENSITY: ["info_density"],
    InterventionDimension.LOCATION_OPTION_COUNT: ["max_locations"],
    InterventionDimension.MEMORY_INJECTION: ["memory_injected"],
    InterventionDimension.EXPLANATION_STYLE: ["explanation_style"],
    InterventionDimension.UNDERSTOODNESS_STYLE: ["understoodness_style"],
}


def validate_dimension(dimension: str) -> InterventionDimension:
    """Validate and return an InterventionDimension enum value.

    Raises ValueError if the dimension is not in the taxonomy.
    """
    try:
        return InterventionDimension(dimension)
    except ValueError:
        valid = [d.value for d in InterventionDimension]
        raise ValueError(
            f"Unknown intervention dimension: {dimension!r}. "
            f"Valid dimensions: {valid}"
        ) from None


def validate_variant_value(
    dimension: InterventionDimension,
    variant_value: str,
) -> None:
    """Validate that a variant value is allowed for the given dimension.

    Raises ValueError if the variant value is not in the allowed set.
    """
    allowed = DIMENSION_VARIANT_VALUES.get(dimension, set())
    if variant_value not in allowed:
        raise ValueError(
            f"Invalid variant value {variant_value!r} for dimension {dimension.value}. "
            f"Allowed values: {sorted(allowed)}"
        )


def get_parameter_keys(dimension: InterventionDimension) -> list[str]:
    """Get the parameter override keys expected for a dimension."""
    return DIMENSION_PARAMETER_TEMPLATE.get(dimension, [])
