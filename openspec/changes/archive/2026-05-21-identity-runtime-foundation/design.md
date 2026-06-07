## Context

Go Now's backend has completed Recovery Awareness Layer — Memory, Timeline, Discovery, and behavioral loops are all operational. But every API request resolves to the same anonymous user via three inconsistent `get_default_user_id()` functions (sessions.py, memory.py, discovery.py). The system has no concept of "who is making this request." This causes data pollution and makes personalization impossible.

The frontend sends no identity information. There is no middleware, no dependency injection for user_id, and PipelineContext does not carry user_id. Four tables (emotion_sessions, recommendations, user_behavior_state, interaction_logs) have `user_id` FKs, but they all point to the same row.

## Goals / Non-Goals

**Goals:**
- Establish per-user identity isolation via device-based anonymous identity
- Single identity resolution path via FastAPI middleware
- RuntimeSession as short-term behavioral consciousness layer
- Frontend device_id generation and propagation
- All existing endpoints migrated to middleware-injected context

**Non-Goals:**
- Login/registration system
- OAuth or social auth
- Multi-device merge
- Account binding or profile UI
- Password or token-based auth
- IdentityState computation engine (spec only, rule-based in future)
- RecoveryCycle (Phase 3)

## Decisions

### D1: Identity abstraction (Identity → DeviceIdentity → User)

**Choice:** Add an `identities` table as the abstract identity layer between DeviceIdentity and User.

**Alternatives considered:**
- Direct device_id → user: Simpler but locks the system to device-only identity. No path to OAuth/login without重构.
- DeviceIdentity only (no Identity table): Loses the abstraction needed for multi-type identity binding later.

**Rationale:** The Identity table enables future identity types (wechat, apple, email) without schema changes. One Identity can bind multiple DeviceIdentities. The User table remains the persistence anchor for long-term data.

### D2: Middleware reads only, service writes

**Choice:** Middleware resolves identity and RuntimeSession via read-only DB queries. It injects `request.state.identity`, `request.state.runtime_session`, `request.state.user_id`. No DB writes in middleware.

**Alternatives considered:**
- Middleware updates RuntimeSession.last_active_at: Simpler but creates side effects in middleware (tracing issues, retry ambiguity, performance risk).
- No middleware, each endpoint resolves: Reverts to current scattered pattern.

**Rationale:** Read-only middleware keeps the request pipeline clean. RuntimeSession lifecycle mutations (extend, close) happen in service layer at appropriate points. This matches FastAPI best practices and avoids middleware-induced DB locks.

### D3: RuntimeSession idle timeout = 60 minutes

**Choice:** RuntimeSession auto-closes after 60 minutes of inactivity. New request after timeout creates a new session.

**Rationale:** Go Now's usage pattern is non-linear and emotion-driven. Users may open, close, and reopen within an hour — still the same behavioral cycle. 60 minutes balances session granularity with natural usage patterns. 15 minutes would over-fragment; 24 hours would lose cycle semantics.

### D4: Frontend device_id via crypto.randomUUID + localStorage

**Choice:** Frontend generates device_id using `crypto.randomUUID()`, persists in `localStorage`, sends as `X-Device-ID` header on every request.

**Rationale:** Standard browser-compatible approach. localStorage persists across tabs and page reloads. No backend dependency for ID generation. Weak identity is acceptable — this is continuity, not security.

### D5: PipelineContext gains user_id

**Choice:** Add `user_id` field to PipelineContext so the spec pipeline can access user identity for future personalization.

**Rationale:** Currently PipelineContext has no user awareness. Adding user_id is a one-line change that enables future spec-level personalization without breaking the frozen pipeline architecture.

## Risks / Trade-offs

- **[device_id spoofing]** → device_id is not auth. Anyone can send any device_id. **Mitigation:** Acceptable for Phase 1. Go Now is not a security-sensitive application. The goal is continuity, not authentication. Phase 2 adds proper auth.
- **[localStorage clearing]** → If user clears browser data, device_id is lost and identity is orphaned. **Mitigation:** The old identity becomes dormant. User gets a new identity. Data is not lost, just disconnected. This is the same as incognito mode.
- **[Middleware performance]** → Each request does 2 DB queries (identity lookup + RuntimeSession lookup). **Mitigation:** Both are simple primary-key lookups with indexes. Acceptable for Phase 1 scale. Redis caching can be added in Phase 2 if needed.
- **[RuntimeSession bloat]** → Many dormant sessions accumulate. **Mitigation:** Periodic cleanup job (or just let is_active=false rows accumulate — they're small).

## Migration Plan

1. Add 3 new tables via Alembic migration (identities, device_identities, runtime_sessions)
2. Add identity modules (core, middleware, services, repositories, schemas, api)
3. Register middleware in main.py
4. Migrate all endpoints to use middleware context
5. Add frontend identity module
6. Verify all endpoints work with device_id

Rollback: Remove middleware, revert endpoints to `get_default_user_id()`. New tables can stay (no data loss).

## Open Questions

1. Should RuntimeSession be created lazily (on first endpoint that needs it) or eagerly (on every request via middleware)? Lazy is more efficient but means some endpoints won't have a RuntimeSession.
2. Should `device/register` return a full IdentityContext (identity + runtime_session) or just identity_id + user_id?
