# Golden Emotional Scenarios

Predefined test scenarios that assert the behavioral pipeline produces correct
emotion analysis, recommendations, and motivation messages for known inputs.

## Immutability Rule

**Golden scenarios are IMMUTABLE once committed.**

- Never edit a `gs_*.json` file after it has been merged to the main branch.
- To change expected behavior, create a new file with an incremented version
  or a new sequential ID (e.g. `gs_007_...`).
- Move superseded files to the `deprecated/` subdirectory. Do not delete them.

## File Naming

```
gs_NNN_<emotion>_<intensity>.json
```

- `NNN` -- three-digit sequential number
- `<emotion>` -- primary emotion (lowercase, underscores)
- `<intensity>` -- `low`, `moderate`, or `high`

## Schema

All files validate against `schema.json` (JSON Schema draft-07). Required
top-level fields: `id`, `name`, `version`, `input`, `emotion_analysis_constraints`,
`recommendation_constraints`, `motivation_constraints`.

## Coverage Matrix

| Emotion      | Low (0.4-0.55) | Moderate (0.6-0.75) | High (0.8-0.95) |
|-------------|----------------|--------------------|-----------------|
| sadness      | gs_001         | --                 | gs_002          |
| anxiety      | --             | gs_003             | --              |
| fatigue      | --             | --                 | gs_004          |
| excitement   | --             | gs_005             | --              |
| loneliness   | --             | gs_006             | --              |

Additional axes: time-of-day context (morning / afternoon / evening / night).

## Usage

```python
from tests.behavioral_e2e.fixtures.golden_scenarios import (
    load_all_golden_scenarios,
    get_golden_scenario,
)

# Load a specific scenario
scenario = get_golden_scenario("gs_001_sadness_low_intensity")

# Load all active scenarios
all_scenarios = load_all_golden_scenarios()
```

## Running

```bash
# Run all golden scenario tests
pytest -m reality_e2e -k golden_scenario

# Run a specific scenario
pytest -m reality_e2e -k "gs_001"
```

## Adding a New Scenario

1. Create `gs_NNN_<emotion>_<intensity>.json` following the naming convention.
2. Validate it against `schema.json`.
3. Commit the file. It is now immutable.
4. Update the coverage matrix above if adding a new emotion or intensity band.
