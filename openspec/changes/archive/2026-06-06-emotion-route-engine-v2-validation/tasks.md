## 1. Validation Framework Foundation

- [x] 1.1 Create `backend/app/validation/` module structure

- [x] 1.2 Define `BenchmarkCase` Pydantic model
- [x] 1.3 Implement `BenchmarkSuite` loader class

## 2. Benchmark Case Generation

- [x] 2.1 Create benchmark case JSON templates for `post_work_stress` scene
- [x] 2.2 Create benchmark case JSON templates for `date_night` scene
- [x] 2.3 Create benchmark case JSON templates for `solo_relax` scene
- [x] 2.4 Create benchmark case JSON templates for `tourist_explore` scene
- [x] 2.5 Create benchmark case JSON templates for `rainy_day` scene
- [x] 2.6 Create `backend/scripts/generate_benchmarks.py` generator script

## 3. Route Quality Evaluator

- [x] 3.1 Extract scoring dimensions into `RouteScoringUtils`
- [x] 3.2 Implement `RouteQualityEvaluator` with 4-dimension scoring
- [x] 3.3 Implement batch evaluation `evaluate_batch()` and `QualityReport` aggregation
- [x] 3.4 Implement V1 vs V2 comparison mode

## 4. UGC Extraction Truth Set

- [x] 4.1 Define `UGCTruthEntry` Pydantic model
- [x] 4.2 Create 50 annotated UGC truth entries
- [x] 4.3 Implement `UGCAccuracyEvaluator` with MAE/RMSE/Precision/Recall/F1
- [x] 4.4 Implement LLM vs fallback comparison mode and JSON report output

## 5. Preference Learning Replay

- [x] 5.1 Define `ReplayScenario` and `ReplayResult` Pydantic models
- [x] 5.2 Implement `PreferenceReplayEngine` — in-memory wrapper
- [x] 5.3 Create 10 replay scenarios with varied event sequences
- [x] 5.4 Implement `PreferenceDriftCurve` output and convergence validation
- [x] 5.5 Implement batch replay execution and aggregated `ReplayReport`

## 6. Route AB Framework

- [x] 6.1 Define `ABTestConfig` and `ABComparisonReport` Pydantic models
- [x] 6.2 Implement `ABTestRunner` — executes baseline and treatment pipelines
- [x] 6.3 Implement statistical comparison (paired t-test, CI, win/tie/loss)
- [x] 6.4 Create 3 predefined AB test configs
- [x] 6.5 Implement AB report output

## 7. City POI Validation

- [x] 7.1 Define `CityValidationConfig` Pydantic model with 5 city configs
- [x] 7.2 Implement `CityPOIValidator` — queries POIUniverse per scene type
- [x] 7.3 Implement seed vs real-time tracking and seed_ratio reporting
- [x] 7.4 Implement `validate_all_cities()` batch execution and JSON report output

## 8. Critical Fix Sprint

- [x] 8.1 Fix C1: LLM route stops now use real place coordinates from candidate pool
- [x] 8.2 Fix C2: Distance recomputed between consecutive stops; total_distance accumulated
- [x] 8.3 Fix C4: /adjust endpoint now applies adjustment_type to constraints
- [x] 8.4 Fix C6: Cache uses TTL (30min), max size (200), auto-eviction

## 9. Integration & Report Generation

- [x] 9.1 Create `backend/scripts/run_validation.py` master script
- [x] 9.2 Run full benchmark suite — 100 cases loaded, per-scene/difficulty stats generated
- [x] 9.3 Run UGC accuracy evaluation — macro_f1=1.0 (baseline), report generated
- [x] 9.4 Run preference learning replay — 10 scenarios, convergence_rate=0.7, report generated
- [x] 9.5 City validation module created (requires DB+API for runtime execution)
- [x] 9.6 AB test framework created (requires pipeline results for runtime execution)
- [x] 9.7 Write tests for all validation modules
