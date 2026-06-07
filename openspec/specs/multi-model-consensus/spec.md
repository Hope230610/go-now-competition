## ADDED Requirements

### Requirement: Multi-model parallel emotion evaluation
The system SHALL invoke multiple AI providers in parallel during the emotion analysis step (Pipeline Step 1), collecting independent evaluations from at least 2 and at most 3 models. Each evaluation SHALL produce an emotion label, intensity (0.0-1.0), and confidence score (0.0-1.0).

#### Scenario: All models return successfully
- **WHEN** the emotion analysis step executes with 3 configured providers
- **THEN** the system SHALL invoke all 3 providers concurrently with `asyncio.gather`, each with an independent 5-second timeout, and collect all successful responses

#### Scenario: One model times out
- **WHEN** one of 3 providers fails to respond within its timeout
- **THEN** the system SHALL proceed with the remaining 2 successful responses and log the timeout event with provider name and duration

#### Scenario: Two or more models fail
- **WHEN** 2 or more providers fail (timeout or error)
- **THEN** the system SHALL fallback to the primary LLM (single-model path) and set `consensus_degraded: true` in the pipeline context

### Requirement: Consensus aggregation algorithm
The system SHALL aggregate multi-model evaluations using a majority-vote strategy with confidence-weighted fallback.

#### Scenario: Majority agreement
- **WHEN** 2 or more models return the same primary emotion label
- **THEN** the system SHALL adopt that label, average the intensity scores of agreeing models, and set consensus confidence to the mean confidence of agreeing models

#### Scenario: Three-way disagreement
- **WHEN** all 3 models return different primary emotion labels
- **THEN** the system SHALL adopt the result with the highest confidence score and set `consensus_method: "confidence_fallback"`

#### Scenario: Consensus result structure
- **WHEN** consensus aggregation completes
- **THEN** the output SHALL include: `final_emotion`, `final_intensity`, `final_confidence`, `consensus_method` (majority/confidence_fallback), `provider_votes` (list of per-provider results), `consensus_degraded` (boolean)

### Requirement: Provider configuration and registration
The system SHALL support configuring multiple AI providers via environment variables, with each provider having a name, endpoint/API key, model identifier, and priority order.

#### Scenario: Provider environment configuration
- **WHEN** the system starts
- **THEN** it SHALL read provider configs from environment variables in the format `AI_CONSENSUS_PROVIDERS` (JSON array) with each entry containing `name`, `provider_type`, `api_key_env`, `model_id`, and `enabled` flag

#### Scenario: Single provider fallback
- **WHEN** only one provider is configured or only one is enabled
- **THEN** the system SHALL operate in single-model mode without consensus, matching current behavior exactly

### Requirement: Consensus budget isolation
Multi-model consensus calls SHALL consume from a separate budget pool that does not affect the main pipeline's LLM budget for recommendation and motivation steps.

#### Scenario: Budget check before consensus
- **WHEN** the consensus callable is invoked
- **THEN** the system SHALL check the consensus budget pool independently, and if exhausted, fallback to single-model mode

#### Scenario: Budget accounting
- **WHEN** consensus calls complete
- **THEN** the system SHALL record token usage per provider in the consensus budget ledger, separate from main pipeline budget

### Requirement: Consensus audit logging
Every consensus decision SHALL be logged with full provenance for governance review.

#### Scenario: Successful consensus
- **WHEN** consensus aggregation produces a final result
- **THEN** the system SHALL log: session_id, timestamp, per-provider (model_id, emotion_label, intensity, confidence, latency_ms), final_result, consensus_method, and total_consensus_latency_ms

#### Scenario: Degraded consensus
- **WHEN** the system falls back to single-model due to provider failures
- **THEN** the system SHALL log: session_id, timestamp, failed_providers (with error type), fallback_provider, and degradation_reason
