"""Vocabulary Contract Validator — Static analysis for shadow YAML files.

Scans behavioral signature files for forbidden terms that would create
enforcement gravity. This is a static analysis tool, NOT a runtime
enforcement mechanism.

Usage:
    violations = validate_vocabulary("archetype_behavioral_signatures.yaml")
    if violations:
        raise VocabularyViolationError(violations)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


# ---------------------------------------------------------------------------
# Forbidden terms — vocabulary that would create enforcement gravity
# ---------------------------------------------------------------------------

FORBIDDEN_TERMS: list[str] = [
    "risk",
    "severity",
    "threshold",
    "contraindicated",
    "suitable_for",
    "safety_profile",
    "behavioral_safety",
    "unsafe",
    "danger",
    "mitigate",
    "intervene",
    "escalation",
    "max_recommended",
    "forbidden",
    "required_for",
    "compatible_with",
]

# Also forbidden as partial matches (to catch variants like "risk_level")
FORBIDDEN_PREFIXES: list[str] = [
    "risk_",
    "severity_",
    "threshold_",
    "suitable_",
    "contraindicated_",
    "forbidden_",
    "required_",
    "compatible_",
    "max_",
    "min_",
]


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class VocabularyViolation:
    """A single vocabulary contract violation."""
    term: str
    location: str  # e.g. "signatures.quiet_cafe.environmental_texture[2]"
    match_type: str  # "exact" | "prefix"
    file_path: str | None = None


@dataclass
class VocabularyResult:
    """Result of vocabulary validation."""
    passed: bool
    violations: list[VocabularyViolation]

    @property
    def violation_count(self) -> int:
        return len(self.violations)


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------

def _walk_dict(
    data: dict[str, Any],
    path: str = "",
    forbidden_exact: set[str] | None = None,
    forbidden_prefixes: list[str] | None = None,
) -> list[VocabularyViolation]:
    """Recursively walk a dict/list structure checking for forbidden terms."""
    violations: list[VocabularyViolation] = []
    forbidden_exact = forbidden_exact or set()
    forbidden_prefixes = forbidden_prefixes or []

    if isinstance(data, dict):
        for key, value in data.items():
            current_path = f"{path}.{key}" if path else key

            # Check key name
            key_lower = key.lower()
            if key_lower in forbidden_exact:
                violations.append(VocabularyViolation(
                    term=key, location=current_path,
                    match_type="exact",
                ))
            for prefix in forbidden_prefixes:
                if key_lower.startswith(prefix):
                    violations.append(VocabularyViolation(
                        term=key, location=current_path,
                        match_type="prefix",
                    ))

            # Check string values
            if isinstance(value, str):
                val_lower = value.lower()
                if val_lower in forbidden_exact:
                    violations.append(VocabularyViolation(
                        term=value, location=current_path,
                        match_type="exact",
                    ))
                for prefix in forbidden_prefixes:
                    if val_lower.startswith(prefix):
                        violations.append(VocabularyViolation(
                            term=value, location=current_path,
                            match_type="prefix",
                        ))

            # Recurse
            violations.extend(_walk_dict(value, current_path, forbidden_exact, forbidden_prefixes))

    elif isinstance(data, list):
        for i, item in enumerate(data):
            current_path = f"{path}[{i}]"
            if isinstance(item, str):
                item_lower = item.lower()
                if item_lower in forbidden_exact:
                    violations.append(VocabularyViolation(
                        term=item, location=current_path,
                        match_type="exact",
                    ))
                for prefix in forbidden_prefixes:
                    if item_lower.startswith(prefix):
                        violations.append(VocabularyViolation(
                            term=item, location=current_path,
                            match_type="prefix",
                        ))
            elif isinstance(item, (dict, list)):
                violations.extend(_walk_dict(item, current_path, forbidden_exact, forbidden_prefixes))

    return violations


def validate_vocabulary(
    file_path: str | Path,
    forbidden_terms: list[str] | None = None,
    forbidden_prefixes: list[str] | None = None,
) -> VocabularyResult:
    """Validate a YAML file against the vocabulary contract.

    Args:
        file_path: Path to the YAML file to validate
        forbidden_terms: Override default forbidden terms (optional)
        forbidden_prefixes: Override default forbidden prefixes (optional)

    Returns:
        VocabularyResult with pass/fail and any violations found
    """
    path = Path(file_path)
    if not path.exists():
        return VocabularyResult(
            passed=False,
            violations=[VocabularyViolation(
                term="FILE_NOT_FOUND", location=str(path),
                match_type="exact", file_path=str(path),
            )],
        )

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    terms = set(t.lower() for t in (forbidden_terms or FORBIDDEN_TERMS))
    prefixes = forbidden_prefixes or FORBIDDEN_PREFIXES

    violations = _walk_dict(data, forbidden_exact=terms, forbidden_prefixes=prefixes)

    # Set file_path on all violations
    for v in violations:
        # dataclass is frozen, so we create new instances
        pass  # violations already have location

    return VocabularyResult(
        passed=len(violations) == 0,
        violations=violations,
    )


def validate_all_shadow_files(
    shadow_dir: str | Path | None = None,
) -> dict[str, VocabularyResult]:
    """Validate all shadow YAML files in the emotion_space directory.

    Args:
        shadow_dir: Override directory (defaults to spec/emotion_space/)

    Returns:
        Dict mapping filename to validation result
    """
    if shadow_dir is None:
        shadow_dir = Path(__file__).resolve().parent.parent / "emotion_space"
    else:
        shadow_dir = Path(shadow_dir)

    shadow_files = [
        "archetype_behavioral_signatures.yaml",
    ]

    results: dict[str, VocabularyResult] = {}
    for filename in shadow_files:
        file_path = shadow_dir / filename
        results[filename] = validate_vocabulary(file_path)

    return results
