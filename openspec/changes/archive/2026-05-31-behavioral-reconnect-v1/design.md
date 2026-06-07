## Context

Go Now's AI pipeline (emotion → scenario → recommendation → motivation) is mature and frozen per phase policy. The pipeline produces a recommendation, the user clicks "出发", an `ActionSession` is created in `NAVIGATING` state, and the map app opens. At this point the system loses contact with the user. The existing `ActionSession` model (`backend/app/models/behavior/action_session.py`) has a state machine (NAVIGATING → DEPARTED → ARRIVED → REFLECTED) but no reconnect metadata. The intervention timing rules in `backend/app/services/behavior/action_intervention.py` define 4 intervention types with specific timing windows but are never called by any scheduler. The reflection endpoint exists (`POST /action/{id}/reflection`) but has no frontend UI.

The core problem: **the behavior loop breaks the moment the user leaves the app.** The system cannot detect unresolved sessions on return, cannot deliver deferred interventions, and cannot evaluate outcomes.

## Goals / Non-Goals

**Goals:**
- Make `ActionSession` a cross-session behavior context container (not just a record)
- Detect unresolved sessions when user returns to app and present re-entry prompts
- Deliver deferred interventions via background scheduler + on-resume API (not WebSocket)
- Track behavioral outcomes (completion level, emotion delta) per action session
- Detect comfort-loop divergence (high engagement but low activation)
- Keep all changes below the frozen AI pipeline — zero impact on emotion → recommendation flow

**Non-Goals:**
- WebSocket real-time infrastructure (user is outside the app during critical moments)
- Push notifications (requires platform-specific setup, future phase)
- Celery/Kafka/Redis Streams (asyncio job queue is sufficient for v1 load)
- Microservice extraction (single FastAPI app)
- Real-time location tracking (privacy + complexity, future phase)
- Personalization UI ("you seem to like X" — too early, risks echo chamber)

## Decisions

### D1: On-resume delivery over WebSocket push

**Choice**: Polling-based re-entry — frontend calls `GET /action/reentry/{user_id}` on app mount, receives unresolved sessions and pending interventions.

**Alternatives considered**:
- WebSocket: Requires persistent connection. User opens map → connection dies. Critical interventions (departure hesitation at 10min, arrival reflection at 30min) happen while user is outside the app. WebSocket cannot deliver these.
- Push notifications: Ideal for out-of-app delivery but requires APNs/FCM setup, user permission, and is platform-specific. Future phase.
- Server-sent events: Same persistent-connection problem as WebSocket.

**Rationale**: The user's behavior flow is: open app → get rec → leave app (hours) → return. The re-entry moment is the ONLY reliable delivery point in v1. The scheduler generates pending interventions server-side; the frontend consumes them on resume.

### D2: Extend ActionSession over new table

**Choice**: Add 4 columns to existing `action_sessions` table: `reconnect_required` (bool), `last_active_at` (datetime), `pending_intervention` (nullable string), `resume_priority` (float).

**Alternatives considered**:
- Separate `action_reconnect_state` table: Cleaner separation but adds JOIN complexity for every action query. The reconnect metadata is inherently 1:1 with ActionSession.
- Redis session store: Fast but ephemeral. If server restarts, reconnect state is lost. PostgreSQL is the source of truth.

**Rationale**: The metadata is co-located with the session. A single table scan for "all unresolved sessions for user X" is simpler and more reliable than a cross-store lookup. The 4 columns add negligible storage.

### D3: asyncio scheduler over Celery

**Choice**: Add a background asyncio task to the existing `CirculationJobQueue` infrastructure that ticks every 60 seconds, evaluates active ActionSessions, and updates `pending_intervention` / `resume_priority`.

**Alternatives considered**:
- Celery beat: Heavy dependency for a single periodic task. The existing `CirculationJobQueue` already handles async job processing with priority and dedup.
- APScheduler: Additional dependency. asyncio.create_task with sleep loop achieves the same for a single scheduler.

**Rationale**: The scheduler is simple — iterate active sessions, evaluate timing rules, update fields. This fits naturally in the existing asyncio infrastructure. At L5+ when the system needs distributed task processing, migrate to Celery.

### D4: Outcome evaluation at 24h+7d, not real-time

**Choice**: Background scheduler creates `OutcomeEvaluationRecord` at 24 hours and 7 days post-recommendation. Emotion delta is computed from the user's next session within the evaluation window.

**Alternatives considered**:
- Real-time evaluation on each event: Too noisy. Single events (click, save) don't indicate outcome.
- Single 7-day evaluation: Misses short-term outcomes. A user who goes out and returns within 2 hours has a clear outcome.

**Rationale**: 24h captures immediate outcomes (went out or didn't). 7d captures delayed patterns. Confidence decays with time since last session (1.0 within 24h, 0.7 within 48h, 0.4 within 7d, skip otherwise) — matching the spec in `behavioral-outcome-learning`.

### D5: Comfort vs activation as dual metric

**Choice**: Track two orthogonal scores: comfort_score (engagement + reflection positivity) and activation_score (departure + arrival + completion). Divergence detection flags when comfort rises but activation falls.

**Alternatives considered**:
- Single "behavior success" score: Conflates two different things. A user who feels comforted but never goes out is a different product value than a user who goes out but doesn't reflect.
- Only track activation: Ignores legitimate comfort use cases. Product spec says L2 (cognitive relief) is primary metric.

**Rationale**: Dual metrics allow the system to discover product-market fit segments. Some users may be "comfort users" (valid), others "activation users" (valid), and the system should not force one path.

## Risks / Trade-offs

**[Risk] Sparse outcome data in early usage** → With <10 users, outcome records will be too few for calibration. **Mitigation**: Reality calibration requires minimum 30 outcome records before activating divergence detection. Below threshold, system uses engagement-based fallback with ×0.5 confidence (per `behavioral-outcome-learning` spec).

**[Risk] Scheduler accuracy with 60s tick** → Intervention timing may be off by up to 60 seconds. **Mitigation**: All timing windows are in minutes/hours (10min, 30min, 2h, 24h). A 60s jitter is negligible. Document as acceptable imprecision.

**[Risk] User ignores re-entry prompts** → If users consistently dismiss resume cards, the reconnect system adds UI noise. **Mitigation**: Resume cards have a dismissal counter. After 3 consecutive dismissals of the same session, suppress re-entry prompts for that session. Track dismissal rate as a signal.

**[Risk] Comfort loop misclassification** → System might flag legitimate comfort use as a problem. **Mitigation**: Divergence detection only flags when comfort ↑ AND activation ↓ for 3+ consecutive weekly windows. Single-week fluctuations are ignored.

**[Risk] ActionSession column migration on active table** → Adding columns to `action_sessions` requires Alembic migration. **Mitigation**: All new columns are nullable with defaults. Zero-downtime migration. No data backfill needed.

## Migration Plan

1. Alembic migration: Add 4 nullable columns to `action_sessions`, create `outcome_evaluation_records` and `reality_calibration_records` tables
2. Backend: Re-entry engine service + API endpoint
3. Backend: Intervention scheduler task
4. Backend: Outcome evaluator service
5. Backend: Reality calibrator service
6. Frontend: Resume Card component on Home.tsx
7. Frontend: Reflection Prompt component on Result.tsx
8. Integration test: Full reconnect flow (create session → leave → return → resume → reflect → evaluate)

Rollback: Drop new tables, drop new columns, remove new endpoints. Existing functionality unaffected.
