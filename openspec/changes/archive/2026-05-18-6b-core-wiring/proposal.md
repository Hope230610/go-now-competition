# 6B-Core Wiring PR: Authority Migration Patch

## Mission

Migrate AI pipeline from LLM-driven recommendation generation to deterministic runtime decision + LLM expression-only rendering.

## Scope

**IN SCOPE (wiring only):**
- Wire EmotionSpaceMatcher into active pipeline
- Feed CognitiveResolution forward to downstream steps
- Enforce ConstraintGate results (hard filter, not audit)
- Remove LLM from recommendation selection
- Single archetype selection (INV-02)
- LLM expression-only prompt

**OUT OF SCOPE:**
- No scoring v2
- No transition_gain
- No candidate expansion
- No diversity system redesign
- No emotion taxonomy changes
- No archetype system restructuring

## Target Architecture

```
User Input
  → CrisisDetector
  → EmotionAnalysis (LLM)
  → CognitiveResolver (rule)
  → EmotionSpaceMatcher (rule) ← NEW ACTIVE
  → ConstraintGate (enforce) ← CHANGED
  → TOP-1 Archetype Selection
  → LLM Expression Layer (narration ONLY)
  → Post Audit
  → Motivation (LLM)
```

## Key Principle

**Before:** LLM = decision maker + narrator
**After:** Runtime = decision maker, LLM = narrator only

## Success Criteria

1. Determinism: same input → same selected archetype
2. LLM isolation: LLM output does NOT change candidate selection
3. Constraint enforcement: invalid candidates never reach LLM
4. Pipeline trace: full path visible (Cognitive → SpaceMatching → Constraint → Selection → Expression)

## Invariants

- INV-01: LLM cannot influence recommendation selection
- INV-02: Only 1 archetype selected per request
- INV-03: Invalid candidates are removed, not ranked
- INV-04: LLM only performs narrative generation
