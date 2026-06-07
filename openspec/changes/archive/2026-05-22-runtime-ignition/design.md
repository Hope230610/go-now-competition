## Context

The Go Now backend is complete (~18K LOC) with a 10-step AI pipeline, safety kernel, and frontend demo. The system has never been run end-to-end as a unified stack. This design defines HOW to ignite it.

**Current state:**
- Backend code: complete, architecture frozen
- Docker Compose: defined (api + db), not yet validated
- Alembic migrations: 7 files, never applied to a live DB
- AI provider: Volcengine (doubao-1-5-pro-32k) active; Gemini key configured but marked "currently unreachable"
- DB credentials mismatch: `.env` uses `postgres:123456`, `docker-compose.yml` uses `postgres:postgres`
- Frontend: complete demo, CORS allows localhost:5173
- Tests: 28+ files, never run against live DB + live AI together

**Key constraint:** Architecture is FROZEN. This is a validation exercise, not a feature launch.

## Goals / Non-Goals

**Goals:**
- Prove full system closure: Frontend → Backend → AI → DB → Frontend
- Establish a repeatable ignition sequence for future environments
- Identify and document any runtime failures before user testing
- Validate that safety kernel (rate limit, budget, timeout) activates correctly

**Non-Goals:**
- Performance optimization
- Production deployment (this is local dev validation)
- New features or pipeline changes
- Multi-user or multi-tenant setup
- Infrastructure hardening

## Decisions

### Decision 1: Three-Tier Ignition Strategy

**Choice:** Offer three options — Conservative, Balanced, Aggressive — instead of a single path.

**Why:** Different risk tolerances and debugging skill levels. A developer comfortable with live debugging should not be slowed by unnecessary safeguards. A cautious developer should not be forced into risky fast-paths.

**Alternatives considered:**
- Single linear plan: rejected — too rigid, doesn't account for developer context
- Fully parallel tracks: rejected — dependencies between layers make this unsafe

### Decision 2: DB Credentials Harmonization

**Choice:** Standardize on `postgres:postgres` (docker-compose default) for local dev, override in `.env` only for non-Docker usage.

**Why:** docker-compose.yml already passes `DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/go_now` as environment override. The `.env` value `postgres:123456` is for bare-metal PostgreSQL. The docker path is self-consistent.

**Alternative:** Change docker-compose to match `.env` — rejected because it would break if someone runs PostgreSQL locally with the default `postgres` password.

### Decision 3: AI Provider Order

**Choice:** Primary = Volcengine (doubao), fallback = Gemini. This matches the current `.env` configuration.

**Why:** Volcengine is the configured and tested provider. Gemini is marked "currently unreachable" in `.env` comments. The ignition should use what works, not what's aspirational.

**Risk:** If Volcengine API key is invalid or rate-limited, the entire L3 check fails. Mitigation: Conservative option includes a manual Volcengine API ping before full pipeline test.

### Decision 4: Seed Data Timing

**Choice:** Run `seed_places.py` after migrations, before API smoke tests.

**Why:** The discovery/recommendation pipeline may reference place data. Seeding after migrations ensures the FK constraints are satisfied. Seeding before API tests ensures recommendations have real data to match against.

### Decision 5: Frontend as Final Validation

**Choice:** Frontend E2E is the LAST step, not parallel with backend validation.

**Why:** If backend fails, frontend testing is meaningless. Backend-first validation isolates failures to the correct layer. Frontend adds no new backend bugs — it only reveals frontend wiring issues.

## Risks / Trade-offs

**[Risk] Volcengine API key expired or rate-limited** → Mitigation: Manual API ping in Conservative/Balanced options; Aggressive option includes a `curl` fallback check.

**[Risk] Docker image build fails due to missing system deps** → Mitigation: Dockerfile already installs gcc + libpq-dev. If build fails, the Dockerfile is the first thing to fix.

**[Risk] Alembic migration fails on fresh DB** → Mitigation: This is expected — it proves the migration chain has bugs. Document the error, fix the migration, re-run.

**[Risk] `.env` credentials don't match docker-compose** → Mitigation: Decision 2 above. Docker-compose overrides are self-consistent for the Docker path.

**[Risk] Safety kernel blocks legitimate test requests** → Mitigation: Safety states are per-device. Test devices get fresh state. If rate limiting triggers, reset safety_states table between test runs.

**[Trade-off] Conservative is slow but safe** → Acceptable. Safety margin is worth 30 extra minutes for a first-time ignition.

**[Trade-off] Aggressive skips intermediate checkpoints** → Acceptable for experienced developers. They can diagnose issues faster than checkpoints can prevent them.

## Migration Plan

1. Fix DB credentials mismatch (align `.env` and `docker-compose.yml`)
2. Build Docker images
3. Start services
4. Apply migrations
5. Seed data
6. Run smoke tests
7. Run frontend
8. Validate stability
9. Document findings

**Rollback:** `docker-compose down -v` removes all data. Re-run from step 2 for a clean slate.

## Open Questions

- Is the Volcengine API key still valid? (Must verify before L3)
- Does `seed_places.py` work with the async session factory? (May need sync adapter)
- Are there any hardcoded paths in the frontend that assume a different API base URL?
