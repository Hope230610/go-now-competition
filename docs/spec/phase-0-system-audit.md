# Phase 0: System Audit — Spec-Driven OS Gap Analysis

## System State Map

### Current Architecture (As-Is)

```
┌─────────────────────────────────────────────────────────────┐
│                    PRESENTING LAYER                         │
│  React Frontend → Direct Gemini API (browser-side)          │
│  go_now_frontend/src/services/geminiService.ts              │
└──────────────────────────┬──────────────────────────────────┘
                           │ (not yet connected)
┌──────────────────────────▼──────────────────────────────────┐
│                    API LAYER                                 │
│  FastAPI → POST /api/v1/sessions/analyze                    │
│  app/main.py → app/api/v1/sessions.py                       │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                 SERVICE ORCHESTRATION                        │
│  app/services/session.py::process_analyze_request()         │
│  8-step linear pipeline, 3 Gemini calls                     │
└──┬────────┬────────┬────────┬───────────────────────────────┘
   │        │        │        │
   ▼        ▼        ▼        ▼
┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐
│Emotion│ │Scene-│ │Recom-│ │Motiv-│
│Service│ │rio   │ │mend  │ │ation │
│       │ │Service│ │Service│ │Service│
└──┬────┘ └──┬───┘ └──┬───┘ └──┬───┘
   │         │        │        │
   ▼         ▼        ▼        ▼
┌─────────────────────────────────────────────────────────────┐
│                    AI LAYER                                  │
│  app/ai/client.py  (GeminiClient)                           │
│  app/ai/parser.py  (JSON extraction + key validation)        │
│  app/ai/normalize.py (clamping, defaults, schema version)    │
│  app/ai/trace.py   (audit trail persistence)                │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    PROMPT LAYER                              │
│  app/prompts/emotion_analysis.txt      ({{user_input}})     │
│  app/prompts/recommendation_generation.txt ({{emotion}},{{scenario}}) │
│  app/prompts/motivation_message.txt    ({{emotion}},{{scenario}},{{recs}}) │
│  Loading: _load_prompt() → Path resolution → str.replace() │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    DATA LAYER                                │
│  11 SQLAlchemy entities · 4 enums · 6 TypedDicts            │
│  2 repositories · PostgreSQL + asyncpg                      │
│  Alembic migrations · UUID public IDs                       │
└─────────────────────────────────────────────────────────────┘
```

### Current AI Pipeline Flow

```
User Text Input
  → [Step 1] Create EmotionSession (status=CREATED)
  → [Step 2] Capture EmotionSnapshot (raw_input JSONB)
  → [Step 3] LLM: Emotion Analysis (gemini) → EmotionAnalysis
  → [Step 4] Rule: Scenario Reasoning (time+emotion) → Scenario
  → [Step 5] LLM: Recommendation Generation (gemini) → Recommendation + Items
  → [Step 6] LLM: Motivation Message (gemini) → MotivationMessage
  → [Step 7] Update Session (status=COMPLETED)
  → [Step 8] Build AnalyzeResponse
```

**Total cost per request:** 3 Gemini API calls, 8 DB flushes, 0 validation checkpoints between AI outputs.

---

## Critical Gaps vs Spec-Driven OS

### GAP 1: No Spec Layer (CRITICAL)

**Current state:** Behavior is defined implicitly across prompt files, service code, normalize.py defaults, and parser.py key lists. No single source of truth.

**Required state:** A Spec Registry that defines ALL AI behavior, domain models, validation rules, and constraints in one authoritative location.

| Aspect | Current | Spec-Driven OS |
|--------|---------|----------------|
| Emotion taxonomy | Scattered in prompt text + normalize.py defaults | Spec-defined enum with rules |
| Recommendation rules | Hardcoded in service logic | Spec-defined constraint set |
| Output schemas | Pydantic models define structure but not AI behavior | Spec defines input→output contracts |
| Prompt behavior | Natural language in .txt files | Compiled from structured Spec |
| AI constraints | None enforceable | Machine-readable rules |

### GAP 2: No Prompt Compiler (CRITICAL)

**Current state:** Prompts are static .txt files loaded at runtime with `str.replace()`. No compilation step. No transformation from domain model to prompt.

**Required state:** A Prompt Compiler that generates prompts from:
- Emotion Taxonomy Spec
- Domain Model Spec
- Recommendation Rules Spec
- AI Behavior Kernel

### GAP 3: No AI Behavior Controller (CRITICAL)

**Current state:** AI behavior is entirely controlled by prompt wording. No runtime constraints. No anti-manipulation rules. No enforcement.

**Required state:** An AI Behavior Controller that enforces:
- Emotional tone policy
- Recommendation constraints (max items, reasoning requirement)
- Anti-manipulation rules
- Schema strict output

### GAP 4: No Runtime Validation Engine (CRITICAL)

**Current state:** 
- `parser.py` validates JSON keys exist
- `normalize.py` clamps values to ranges
- No prompt injection defense
- No output semantic validation
- No cross-step validation

**Required state:** A Validation Engine with:
- Emotion output validator
- Recommendation validator
- Prompt injection detector
- Schema enforcement layer
- Fallback/degradation strategy

### GAP 5: No Spec Enforcement Tests (HIGH)

**Current state:** Tests verify code behavior but not Spec compliance. No test checks "does this AI output match the Spec's required schema?" or "does this prompt comply with the tone policy?"

**Required state:** Test suite that verifies:
- AI output follows Spec-defined schemas
- Emotion classification is consistent with taxonomy
- Recommendation rules are enforced
- Prompt compiler output is deterministic
- No Spec violations in runtime

### GAP 6: AI Execution Pipeline Not Spec-Bound (HIGH)

**Current state:** The 3-step LLM pipeline (emotion → recommendation → motivation) is hardcoded in session.py. Each step calls GeminiClient directly. No abstraction between "what Spec says to do" and "how code executes it."

**Required state:** An Execution Layer where:
- Pipeline steps are defined by Spec
- Each step has Spec-defined input/output contracts
- Step execution is validated against Spec before returning

### GAP 7: No Domain-to-Prompt Mapping (MEDIUM)

**Current state:** Prompt templates contain domain terms (emotion labels, scenario types) as natural language. The mapping from domain model → prompt content is implicit.

**Required state:** Explicit mapping layer that translates:
- EmotionTaxonomy → prompt emotion vocabulary
- ScenarioType → prompt context descriptions
- RecommendationRules → prompt constraints

---

## Risk Assessment

| Risk | Severity | Impact | Mitigation |
|------|----------|--------|------------|
| Prompt injection (no defense) | CRITICAL | AI output manipulation, data exfiltration | Input sanitization + injection detection in Validation Engine |
| No Spec = no behavioral contract | CRITICAL | AI behavior drifts silently, untestable | Spec Registry as single source of truth |
| Prompt hardcoding makes changes dangerous | HIGH | Small prompt edits can break entire pipeline | Prompt Compiler generates from Spec |
| No output semantic validation | HIGH | Invalid/inappropriate AI responses reach users | Runtime Validation Engine |
| 3 sequential Gemini calls with no inter-step validation | HIGH | Error in step 1 propagates through steps 2-3 | Spec-enforced validation checkpoints |
| Inconsistent validation limits (2000 vs 10000) | MEDIUM | Boundary confusion, potential bypass | Spec-defined limits, single enforcement point |
| API key committed in plaintext (4 files) | MEDIUM | Key compromise | Remove from .env.example, rotate key |
| Legacy go_now_backend/ creates confusion | LOW | Developer confusion about active codebase | Document deprecation, consider removal |
