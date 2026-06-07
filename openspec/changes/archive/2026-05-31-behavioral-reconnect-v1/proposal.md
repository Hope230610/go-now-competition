## Why

After a recommendation is delivered, the user immediately leaves the app (opens map, walks away). The current system treats each session as stateless — when the user returns hours later, the system has no memory of the unresolved behavioral chain. The existing `ActionSession` model and state machine exist but lack reconnect metadata, and the intervention timing rules in `action_intervention.py` are defined but never triggered by any scheduler. This means the "behavior loop" breaks the moment the user closes the app. The product cannot learn from real outcomes, and interventions cannot reach users at the right moment.

## What Changes

- **ActionSession reconnect metadata**: Add `reconnect_required`, `last_active_at`, `pending_intervention`, `resume_priority` fields to the existing ActionSession model so it functions as a behavior context container across sessions.
- **Behavioral Re-entry Engine**: New backend module that detects unresolved action sessions on app resume and returns them as priority-ordered re-entry prompts to the frontend.
- **Deferred Intervention Scheduler**: Background asyncio scheduler that evaluates active ActionSessions against the existing timing rules in `action_intervention.py` and queues pending interventions for delivery on next app open.
- **On-resume intervention delivery**: New API endpoint that returns pending interventions and unresolved sessions when the user opens the app, replacing the WebSocket-first approach.
- **Outcome Evaluation Record**: New `outcome_evaluation_records` table tracking completion level, reflection score, emotion delta, and intervention count per action session.
- **Reality Calibration Record**: New `reality_calibration_records` table computing comfort-score vs activation-score divergence per user over rolling windows.
- **Frontend Resume Card**: New component on Home.tsx showing unresolved sessions with re-entry prompts ("上次那次散步后来怎么样了？").
- **Frontend Reflection Prompt**: Missing UI for the existing `POST /action/{id}/reflection` endpoint — simple emotional self-report after arrival.

## Capabilities

### New Capabilities
- `behavioral-reentry`: On-resume session detection, unresolved session prioritization (P0: reflection pending, P1: departure unconfirmed, P2: abandonment risk), and re-entry prompt generation.
- `deferred-intervention`: Background scheduler tick for evaluating action intervention timing rules, pending intervention queue, and on-resume delivery mechanism.
- `outcome-evaluation`: OutcomeEvaluationRecord creation at 24h/7d post-recommendation, completion level scoring (0-3), emotion delta computation, and sparse feedback fallback.
- `reality-calibration`: Comfort-score vs activation-score tracking, divergence detection (`comfort_loop_risk` flag), and confidence decay when predictions diverge from behavior.

### Modified Capabilities
- `intervention-timing`: Extend with scheduler-driven evaluation — current spec says "when the user reopens the app" but has no scheduler or delivery mechanism.
- `action-flow`: Extend ActionSession with reconnect metadata fields for cross-session persistence.

## Impact

- **Backend models**: 2 new tables (`outcome_evaluation_records`, `reality_calibration_records`), 1 altered table (`action_sessions` — 4 new columns).
- **Backend services**: 4 new modules (reentry engine, intervention scheduler, outcome evaluator, reality calibrator), 1 new API endpoint (`GET /action/reentry/{user_id}`).
- **Frontend**: 2 new components (Resume Card, Reflection Prompt), 1 modified page (Home.tsx integration).
- **Infrastructure**: New asyncio background scheduler task in existing `CirculationJobQueue` or standalone.
- **Architecture**: Aligns with phase policy — does NOT touch the frozen AI pipeline (emotion → recommendation). All changes are below the pipeline output layer.
- **Dependencies**: No new external dependencies. Uses existing asyncio scheduler, PostgreSQL, FastAPI.
