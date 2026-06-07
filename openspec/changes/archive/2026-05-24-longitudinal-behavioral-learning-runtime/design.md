## Context

Go Now's current runtime learns short-term adaptive preferences (EMA-based, 7-30 day windows). It can answer "what does the user like right now?" but not "what helps this user recover over weeks?" or "when should the system back off?"

The existing infrastructure provides: behavior events, preference signals, behavioral interpretations, recovery-seeking detection, and adaptive intervention. All learning is rule-based/EMA — no ML models. The governance layer enforces permitted/prohibited signal dimensions with audit trails.

P3.3 extends this into longitudinal behavioral intelligence while maintaining the product philosophy: low-pressure, emotionally safe, non-addictive, non-manipulative.

## Goals / Non-Goals

**Goals:**
- Model emotional recovery cycles (duration, velocity, relapse patterns) across sessions
- Maintain multi-timescale preference memory (session → 7d → 30d → 90d+) with independent decay
- Learn temporal behavioral rhythms (time-of-day, weekday/weekend, fatigue cycles)
- Evaluate recommendation outcomes via emotional relief and recovery signals, not clicks
- Prevent self-reinforcing hallucinated learning through reality calibration
- Extend governance boundaries for longitudinal scope

**Non-Goals:**
- ML model serving (all learning remains rule-based/EMA)
- Cross-user learning or collaborative filtering
- Real-time streaming processing
- User-facing longitudinal dashboard (observability endpoints only for admin)
- Psychological profiling or mental health prediction
- Engagement optimization or addictive loops

## Decisions

### D1: Separate longitudinal state from existing preference signals

**Decision**: Create dedicated `LongitudinalPreferenceState` table rather than extending `PreferenceSignal`.

**Rationale**: Existing `PreferenceSignal` is designed for single-timescale EMA with one decay_rate. Longitudinal learning requires separate state per timescale (session/7d/30d/90d+) with independent update cadences. Coupling them would complicate the existing signal pipeline and risk breaking short-term adaptive scoring.

**Alternatives considered**:
- Extend PreferenceSignal with timescale column: Rejected — would require refactoring all existing signal consumers (aggregator, decay, scoring) to handle multi-timescale logic.
- Store longitudinal state in JSONB on UserBehaviorState: Rejected — loses queryability and auditability.

### D2: Recovery cycle engine uses session-pair analysis, not continuous tracking

**Decision**: Model recovery as transitions between emotion sessions (session N → session N+1) rather than continuous emotional state tracking.

**Rationale**: Go Now receives discrete user interactions, not continuous monitoring. Each session captures an emotion state. Recovery is inferred from the delta between consecutive sessions: did the user's state improve, stabilize, or decline? This avoids the surveillance implication of continuous tracking.

**Alternatives considered**:
- Continuous emotional monitoring: Rejected — requires invasive tracking, violates product philosophy.
- Event-level recovery tracking: Too granular, produces noisy signals with low confidence.

### D3: Temporal patterns use weekly/bucket aggregation, not per-event timestamps

**Decision**: Aggregate temporal signals into weekly buckets (hour-of-day × day-of-week matrix) rather than tracking individual event timestamps.

**Rationale**: Individual timestamps are noisy and PII-sensitive. Weekly buckets capture behavioral rhythms (e.g., "user tends to seek recovery on weekday evenings") without storing exact timestamps. Buckets naturally handle drift through EMA updates.

**Alternatives considered**:
- Raw timestamp storage: Rejected — PII risk, no aggregation benefit.
- Daily bucket aggregation: Too fine-grained for cold start, requires more data to converge.

### D4: Outcome evaluation uses delayed scoring with confidence decay

**Decision**: Evaluate recommendation outcomes 24h and 7 days after recommendation, not at interaction time.

**Rationale**: "Did this recommendation help?" cannot be answered at click time. Emotional relief and recovery signals manifest hours or days later. The system evaluates outcomes by comparing the user's next session emotion state to their state at recommendation time. Confidence decays if no follow-up session occurs.

**Alternatives considered**:
- Immediate outcome scoring at click time: Captures engagement, not actual help.
- Single delayed evaluation at 7d: Misses short-term relief signals.

### D5: Reality alignment uses user correction signals as ground truth

**Decision**: User correction signals (dismiss, negative feedback, "not helpful") serve as ground truth for reality calibration. When longitudinal patterns conflict with recent correction signals, correction signals win.

**Rationale**: The system must remain grounded in real behavior. Longitudinal patterns can drift into self-reinforcing loops if the system only validates against its own predictions. User corrections break the feedback loop.

**Alternatives considered**:
- A/B testing against user outcomes: Not feasible at MVP scale.
- External validation API: No suitable external service exists for emotional mobility.

### D6: Governance v2 adds explicit prohibition list and mandatory audit trail

**Decision**: Extend the existing governance spec with a specific prohibited-signal list and mandatory audit logging for all longitudinal inferences.

**Rationale**: Longitudinal learning amplifies governance risks. The system now models patterns over months, which could be misused for psychological profiling. Explicit prohibition and audit trails are necessary guardrails.

## Risks / Trade-offs

**[Risk] Behavioral overfitting to short observation history** → Mitigation: Confidence gating requires minimum observation count (≥5 sessions) before longitudinal signals influence scoring. Cold-start defaults to fixed weights.

**[Risk] Preference identity locking** → Mitigation: All longitudinal signals have decay rates. Long-term signals use 90d+ half-life but never reach 1.0 confidence. Users can always override via recent behavior.

**[Risk] False recovery inference** → Mitigation: Recovery cycle engine requires ≥3 session pairs before producing recovery velocity. Single-improvement sessions are treated as noise.

**[Risk] Temporal pattern drift** → Mitigation: Weekly buckets use EMA with 30d half-life. Seasonal changes are handled by maintaining a "current season" bucket that rotates quarterly.

**[Risk] Intervention dependency** → Mitigation: Governance v2 enforces maximum intervention frequency caps and mandatory cooldown periods. Longitudinal data cannot override cooldown logic.

**[Risk] Self-reinforcing learning loops** → Mitigation: Reality alignment layer compares longitudinal predictions against actual user outcomes. Confidence decays when predictions diverge from reality.

**[Risk] Governance scope creep** → Mitigation: Prohibited-signal list is explicit and immutable. Any new signal category requires governance review. Audit trail is append-only.
