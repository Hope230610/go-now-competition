## Why

Go Now now has Memory, Recovery Runtime, Timeline, and behavioral loops — all keyed to `user_id`. But the system resolves every request to the same anonymous user via three inconsistent `get_default_user_id()` functions. This causes data pollution, memory corruption, and makes personalization impossible. The system must establish per-user identity boundaries before any further personalization work.

## What Changes

- **New identity abstraction layer**: `Identity` (abstract anchor) + `DeviceIdentity` (device binding) + `RuntimeSession` (short-term behavioral consciousness). Three new DB tables.
- **Middleware-based identity resolution**: Single `X-Device-ID` header → `request.state.identity` + `request.state.runtime_session` + `request.state.user_id`. Replaces all scattered user resolvers.
- **Device registration API**: `POST /api/v1/device/register` — creates/looks up identity from device_id.
- **Delete duplicate user resolvers**: Remove `get_default_user_id()` from sessions.py, `_get_user_id()` from memory.py and discovery.py. All endpoints use middleware-injected context.
- **RuntimeSession lifecycle**: Auto-create on first request, extend on activity, auto-close after 60min idle.
- **IdentityState (spec only, not implemented)**: ACTIVE / DORMANT / RETURNING / FRAGMENTED states defined for future use.
- **Frontend device identity**: `lib/identity.ts` generates device_id, stores in localStorage, sends `X-Device-ID` header on all requests.

## Capabilities

### New Capabilities
- `identity-runtime`: Core identity abstraction — Identity model, identity resolution, middleware context injection, IdentityState lifecycle spec. The foundation for all per-user data isolation.
- `device-identity`: Device binding — DeviceIdentity model, device registration API, frontend device_id management. The Phase 1 authentication mechanism (weak identity, no login).
- `runtime-session`: Runtime consciousness — RuntimeSession model, session lifecycle (create/extend/close), idle timeout policy. The short-term behavioral context container.

### Modified Capabilities
- `event-backbone`: All event ingestion endpoints must resolve user_id from middleware context instead of `get_default_user_id()`. No requirement changes to event taxonomy or lifecycle — only the identity resolution source changes.
- `recovery-memory`: Memory API endpoints must resolve user_id from middleware context. No requirement changes to memory summary or timeline behavior.
- `discovery-feed`: Discovery feed endpoint must resolve user_id from middleware context. No requirement changes to feed composition.

## Impact

- **Backend**: 6 new modules (core, middleware, services, repositories, schemas, api), 3 new DB tables (Alembic migration), 5 API endpoints modified (identity resolution), 1 new endpoint (device register).
- **Frontend**: 1 new module (lib/identity.ts), all API calls modified to include X-Device-ID header, App.tsx bootstrap for device registration.
- **Database**: 1 Alembic migration adding `identities`, `device_identities`, `runtime_sessions` tables. Existing `users` table unchanged. All existing `user_id` FKs unchanged.
- **Governance**: No pipeline changes. No new LLM calls. Safety/Governance layers untouched. Middleware is read-only (no DB writes in middleware).
