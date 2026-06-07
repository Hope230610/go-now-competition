## ADDED Requirements

### Requirement: Benchmark Case Schema

The system SHALL define a standardized `BenchmarkCase` schema with the following fields:
- `id`: unique case identifier (string, format `SCENE-NNN`)
- `scene_type`: one of `post_work_stress`, `date_night`, `solo_relax`, `tourist_explore`, `rainy_day`
- `user_input`: natural language user description (string, Chinese)
- `emotion_tag`: primary emotion label (string)
- `constraints`: object with optional fields `budget_yuan`, `duration_minutes`, `queue_tolerance`, `walking_preference`, `companions`, `weather`
- `expected_output`: object with `min_stops`, `max_stops`, `required_scene_types`, `forbidden_scene_types`, `min_emotion_fit_score`
- `difficulty`: one of `easy`, `medium`, `hard`

#### Scenario: Valid benchmark case structure
- **WHEN** a benchmark case JSON file is loaded
- **THEN** it SHALL pass Pydantic validation against `BenchmarkCase` model without errors

#### Scenario: Scene type coverage
- **WHEN** the full benchmark suite is loaded
- **THEN** each of the 5 scene types SHALL have at least 15 cases

### Requirement: Benchmark Case Generation

The system SHALL provide a generator script at `backend/scripts/generate_benchmarks.py` that produces benchmark cases across 5 scenario categories. Each category SHALL have template variations for difficulty levels.

#### Scenario: Generate minimum case count
- **WHEN** the generator runs with default parameters
- **THEN** it SHALL produce at least 100 valid `BenchmarkCase` instances stored as individual JSON files under `backend/app/validation/benchmarks/cases/{scene_type}/`

#### Scenario: Case determinism
- **WHEN** the generator runs twice with the same seed
- **THEN** it SHALL produce identical case sets

### Requirement: Benchmark Suite Loader

The system SHALL provide a `BenchmarkSuite` class that loads all cases from disk, validates them, and provides query methods:
- `load_all() -> list[BenchmarkCase]`
- `load_by_scene(scene_type) -> list[BenchmarkCase]`
- `load_by_difficulty(difficulty) -> list[BenchmarkCase]`
- `get_case(case_id) -> BenchmarkCase`

#### Scenario: Load and filter by scene type
- **WHEN** `suite.load_by_scene("solo_relax")` is called
- **THEN** it SHALL return only cases where `scene_type == "solo_relax"`

#### Scenario: Missing case ID
- **WHEN** `suite.get_case("NONEXISTENT-001")` is called
- **THEN** it SHALL raise `CaseNotFoundError`
