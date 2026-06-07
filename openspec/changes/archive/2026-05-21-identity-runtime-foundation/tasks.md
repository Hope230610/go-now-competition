## 1. Database Migration

- [x] 1.1 Create Alembic migration adding 3 tables: `identities` (id, identity_type, user_id FK, state, created_at, updated_at), `device_identities` (device_id UUID PK, identity_id FK, platform, created_at, last_seen_at), `runtime_sessions` (id, identity_id FK, started_at, last_active_at, is_active, emotion_sessions_count). Add indexes on device_id and identity_id. **Governance: New tables only. No existing table modification.**
- [ ] 1.2 Verify migration applies cleanly on existing database with existing data. Verify no data loss on users, emotion_sessions, recommendations, interaction_logs, user_behavior_state tables. **Governance: None.**

## 2. Backend — Identity Models & Repository

- [x] 2.1 Create `models/identity/__init__.py`, `models/identity/identity.py` (Identity model), `models/identity/device_identity.py` (DeviceIdentity model), `models/identity/runtime_session.py` (RuntimeSession model). Use existing mixins (IDMixin, TimestampMixin). Add relationships to User model. **Governance: New models only. No existing model changes.**
- [x] 2.2 Create `repositories/identity.py` with methods: `get_identity_by_device_id(device_id)`, `create_identity_with_device(device_id, platform)`, `get_active_runtime_session(identity_id)`, `create_runtime_session(identity_id)`. **Governance: New repository. No existing repository changes.**
- [x] 2.3 Register new models in `models/__init__.py` exports. **Governance: None.**

## 3. Backend — Identity Core & Middleware

- [x] 3.1 Create `core/identity.py` with `resolve_identity_context(db, device_id)` function — reads DeviceIdentity → Identity → User, returns IdentityContext dataclass with identity, user_id, runtime_session. Read-only, no DB writes. **Governance: Core module. No pipeline changes.**
- [x] 3.2 Create `middleware/identity.py` with FastAPI middleware — extracts `X-Device-ID` header, calls `resolve_identity_context`, injects `request.state.identity`, `request.state.user_id`, `request.state.runtime_session`. Returns 401 if header missing or device not found. **Governance: Middleware is read-only. No DB writes.**
- [x] 3.3 Register middleware in `main.py` (after CORS, before routes). **Governance: None.**

## 4. Backend — Device Registration API

- [x] 4.1 Create `schemas/identity.py` with `DeviceRegisterRequest` (device_id: UUID, platform: str | None) and `DeviceRegisterResponse` (identity_id: int, user_id: int). **Governance: None.**
- [x] 4.2 Create `services/identity.py` with `register_device(db, device_id, platform)` — checks existing DeviceIdentity, creates User + Identity + DeviceIdentity if new, returns response. **Governance: New service. No existing service changes.**
- [x] 4.3 Create `api/v1/device.py` with `POST /api/v1/device/register` endpoint. Register router in `api/v1/__init__.py`. **Governance: New endpoint. No existing endpoints modified.**

## 5. Backend — Endpoint Migration

- [x] 5.1 Modify `api/v1/sessions.py`: Remove `get_default_user_id()` function. Replace `user_id = await get_default_user_id(db)` with `user_id = request.state.user_id`. Add `request: Request` parameter to analyze endpoint. **Governance: Identity resolution change. No pipeline logic change.**
- [x] 5.2 Modify `api/v1/memory.py`: Remove `_get_user_id()` function. Replace `user_id = await _get_user_id(db)` with `user_id = request.state.user_id` in both endpoints. Add `request: Request` parameter. **Governance: Identity resolution change.**
- [x] 5.3 Modify `api/v1/discovery.py`: Remove `_get_user_id()` function. Replace `user_id = await _get_user_id(db)` with `user_id = request.state.user_id`. Add `request: Request` parameter. **Governance: Identity resolution change.**
- [ ] 5.4 Verify `api/v1/feedback.py` and `api/v1/events.py` still work — they already get user_id from `session.user_id`, not from `get_default_user_id()`. No changes needed, but verify middleware context doesn't interfere. **Governance: None.**

## 6. Backend — PipelineContext Update

- [x] 6.1 Add `user_id: int | None = None` field to `PipelineContext` in `spec/runtime/context.py`. **Governance: PipelineContext is internal data carrier, not a pipeline step. No spec logic change.**
- [x] 6.2 Modify `PipelineAdapter.execute()` to set `context.user_id = user_id` from the function parameter (already passed). **Governance: One line addition. No pipeline logic change.**

## 7. Frontend — Device Identity Module

- [x] 7.1 Create `lib/identity.ts` with: `getOrCreateDeviceId()` (generates UUID via crypto.randomUUID, persists to localStorage), `getDeviceId()` (reads from localStorage), `registerDevice(deviceId, platform?)` (calls POST /device/register). **Governance: None.**
- [x] 7.2 Modify `App.tsx` to call `getOrCreateDeviceId()` and `registerDevice()` on mount. Store identity context in Zustand or module-level state. **Governance: None.**

## 8. Frontend — API Header Injection

- [x] 8.1 Create a shared `fetchWithIdentity` wrapper in `services/apiService.ts` that adds `X-Device-ID` header to all requests. Modify `analyzeEmotion`, `submitFeedback`, `getMemorySummary`, `getMemoryTimeline`, `getDiscoveryFeed` to use the wrapper. **Governance: None.**
- [x] 8.2 Modify `services/eventService.ts` to include `X-Device-ID` header in all event emission requests. **Governance: None.**

## 9. Backend — Update User Model Relationships

- [x] 9.1 Add `identities` relationship to `User` model in `models/user/user.py`: `Mapped[list["Identity"]] = relationship("Identity", back_populates="user")`. **Governance: Additive relationship. No existing relationship changes.**

## 10. Integration Verification

- [ ] 10.1 Run Alembic migration on test database. Verify 3 new tables created. Verify existing tables unchanged. **Governance: None.**
- [ ] 10.2 Test device registration: POST /device/register with new device_id → creates User + Identity + DeviceIdentity. POST again → returns existing. **Governance: None.**
- [ ] 10.3 Test middleware: Request with valid X-Device-ID → passes. Request without header → 401. Request with unknown device_id → 401. **Governance: None.**
- [ ] 10.4 Test endpoint migration: POST /sessions/analyze with X-Device-ID → creates EmotionSession with correct user_id. GET /user/memory/summary → returns data for the same user. **Governance: None.**
- [ ] 10.5 Test data isolation: Two different device_ids → two different user_ids → separate memories, recommendations, behavior states. **Governance: None.**
- [ ] 10.6 Run full backend test suite to verify no regressions. **Governance: None.**
