"""Golden scenario loader.

Golden scenarios are versioned JSON files that define expected behavior
for the behavioral E2E pipeline. They are IMMUTABLE once committed.
"""

import json
from pathlib import Path

_SCENARIOS_DIR = Path(__file__).parent


def load_golden_scenario(filename: str) -> dict:
    """Load a single golden scenario by filename.

    Args:
        filename: JSON filename (e.g. "gs_001_sadness_low_intensity.json").

    Returns:
        Parsed golden scenario dict.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    path = _SCENARIOS_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))


def load_all_golden_scenarios() -> list[dict]:
    """Load all active golden scenarios (gs_*.json), sorted by filename.

    Returns:
        List of parsed golden scenario dicts.
    """
    scenarios = []
    for p in sorted(_SCENARIOS_DIR.glob("gs_*.json")):
        scenarios.append(json.loads(p.read_text(encoding="utf-8")))
    return scenarios


def get_golden_scenario(scenario_id: str) -> dict:
    """Find a golden scenario by its ``id`` field.

    Args:
        scenario_id: The scenario id value (e.g. "gs_001_sadness_low_intensity").

    Returns:
        Parsed golden scenario dict.

    Raises:
        KeyError: If no scenario matches the given id.
    """
    for p in _SCENARIOS_DIR.glob("gs_*.json"):
        data = json.loads(p.read_text(encoding="utf-8"))
        if data["id"] == scenario_id:
            return data
    raise KeyError(f"Golden scenario not found: {scenario_id}")
