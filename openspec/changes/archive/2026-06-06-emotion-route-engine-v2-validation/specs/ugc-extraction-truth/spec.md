## ADDED Requirements

### Requirement: UGC Truth Set Schema

The system SHALL define a `UGCTruthEntry` schema:
- `poi_id`: place identifier (string)
- `poi_name`: place name (string)
- `poi_category`: category type (string)
- `reviews`: list of raw review texts (list[string], 3-10 reviews)
- `ground_truth`: `UGCFeatureVector` with all 6 dimensions annotated by humans (float, 0.0-1.0)
- `annotator_count`: number of human annotators who labeled this entry (int)
- `inter_annotator_agreement`: Cohen's Kappa or Fleiss' Kappa score (float)

#### Scenario: Valid truth entry structure
- **WHEN** a truth entry JSON file is loaded
- **THEN** it SHALL pass Pydantic validation against `UGCTruthEntry` model

### Requirement: Truth Set Size and Coverage

The truth set SHALL contain at least 50 annotated entries covering at least 6 POI categories: cafe, park, restaurant, bookstore, museum, spa.

#### Scenario: Minimum category coverage
- **WHEN** the truth set is loaded
- **THEN** each of the 6 categories SHALL have at least 5 entries

### Requirement: Extraction Accuracy Metrics

The system SHALL provide `UGCAccuracyEvaluator` that computes:
- Per-dimension MAE (Mean Absolute Error) between predicted and ground truth scores
- Per-dimension RMSE
- Overall Precision/Recall/F1 for binary classification (threshold = 0.5: "high" vs "low" for each dimension)
- Macro-averaged F1 across all 6 dimensions

#### Scenario: Accuracy evaluation on known input
- **WHEN** a `UGCExtractor` output is compared against the truth set entry for the same POI
- **THEN** the evaluator SHALL output per-dimension MAE and the macro F1 score

#### Scenario: High-quality extraction passes threshold
- **WHEN** the macro F1 score across the full truth set is computed
- **THEN** the system SHALL report whether it meets the target threshold of F1 >= 0.75

### Requirement: Extraction Source Tracking

Each evaluation result SHALL record whether the extraction used LLM or fell back to category defaults (`used_llm: bool`).

#### Scenario: LLM vs fallback comparison
- **WHEN** the truth set is evaluated with LLM extraction and with category default fallback
- **THEN** the report SHALL show separate accuracy metrics for LLM-sourced and fallback-sourced results

### Requirement: Accuracy Report Output

The evaluator SHALL produce a JSON report with:
- Per-dimension MAE, RMSE, Precision, Recall, F1
- Macro-averaged F1
- Per-category breakdown
- LLM vs fallback comparison
- Pass/fail status against target threshold

#### Scenario: Report file generation
- **WHEN** evaluation completes
- **THEN** a JSON report SHALL be written to `backend/app/validation/reports/ugc_accuracy_report.json`
