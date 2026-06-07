## Why

P3-C Governance Mainline has defined *what* needs to exist (RiskScorer, PreRewardValidator, AdaptiveLearningPauseGate, extended audit log), but the actual implementation architecture — how these modules connect to the existing Behavior OS, what interfaces they expose, how async orchestration flows, and what the governance lifecycle looks like at runtime — has not been designed. Without this, implementation will produce ad-hoc integrations that break the existing architectural patterns (pure computation first, async DB layer, circulation pipeline stages, append-only audit via dicts).

## What Changes

- **New: Governance package layout** — `backend/app/services/governance/` with 6 modules following existing service archetypes (pure computation + async DB wrapper)
- **New: Service boundary contracts** — Pydantic schemas and dataclasses defining every interface between governance modules and the rest of the Behavior OS
- **New: Governance lifecycle state machine** — formalized states (IDLE → SCORING → COMPUTING → VALIDATING → PAUSING → COMPLETE/REJECTED/FROZEN) with explicit transitions
- **New: Async orchestration integration** — governance stage wired into the existing `CirculationStage` pipeline as a hard gate between `DELAYED_OUTCOME_EVALUATION` and `ADAPTIVE_REFRESH`
- **New: Event contracts** — typed event dataclasses for every governance event (risk_scored, reward_computed, reward_accepted/rejected/ignored, adaptive_learning_paused/resumed)
- **New: Repository interfaces** — async DB layer for `governance_learning_state` and extended `governance_audit_log` following existing repository patterns
- **New: Audit persistence flow** — append-only write path with SQLAlchemy enforcement, dict-based audit entries persisted by orchestrator (not by enforcer)
- **New: E2E runtime sequencing** — complete request lifecycle from post-session trigger through governance to adaptive layer gate

## Capabilities

### New Capabilities

- `governance-architecture`: Package layout, module structure, service boundaries, and dependency graph for the governance runtime. Defines where each module lives, what it imports, and what it exports.
- `governance-lifecycle`: State machine governing the governance pipeline execution flow. Defines states, transitions, error handling, and recovery.
- `governance-event-contracts`: Typed dataclass definitions for every event flowing through the governance pipeline. Defines the exact shape of RiskProfile, ValidationDecision, PauseState, and audit entries.
- `governance-async-orchestration`: Integration of governance stage into the existing CirculationStage pipeline. Defines stage registration, gate behavior, context flow, and error propagation.
- `governance-repository-interfaces`: Async DB layer for governance state persistence. Defines repository methods, session handling, and upsert patterns for governance_learning_state and extended governance_audit_log.

### Modified Capabilities

- `orchestration-observability`: The existing orchestration observability spec needs a requirement for governance stage metrics (rejection rate, pause events, risk score distribution).

## Impact

- **New package**: `backend/app/services/governance/` (6 Python modules + `__init__.py`)
- **New repository**: `backend/app/repositories/governance_repository.py`
- **New schemas**: `backend/app/schemas/governance.py` (RiskProfile, ValidationDecision, PauseState, event contracts)
- **New models**: `backend/app/models/runtime/governance_learning_state.py`
- **Modified**: `backend/app/services/orchestration/orchestrator.py` (register governance stage)
- **Modified**: `backend/app/services/orchestration/stages/` (new governance reward stage)
- **Modified**: `backend/app/services/pipeline_adapter.py` (governance-gated scoring fallback)
- **Modified**: `backend/app/models/runtime/governance_audit_log.py` (extended columns)
- **Alembic migration**: 018_governance_runtime.py (4 table changes)
