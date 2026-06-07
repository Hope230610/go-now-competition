# Frontend Contracts

API contract between the Go Now backend and frontend. Defines the response shape, guarantees, and stability requirements.

---

## AnalyzeResponse Schema

**File:** `schemas/session.py`
**Type:** `pydantic.BaseModel`

```json
{
  "session_id": "string",
  "emotion_analysis": {
    "primary_emotion": "string",
    "secondary_emotion": "string | null",
    "intensity": "integer (1-10)",
    "confidence": "float (0.0-1.0)",
    "raw_labels_matched": ["string"]
  },
  "scenario_reasoning": {
    "scenario_type": "string",
    "strategy": "string",
    "time_context": "string",
    "confidence": "float (0.0-1.0)",
    "matched_rules": ["string"]
  },
  "recommendations": [
    {
      "title": "string",
      "description": "string",
      "reason": "string",
      "location_name": "string",
      "activity_type": "string",
      "estimated_time": "string",
      "motivation_message": "string"
    }
  ],
  "motivation_message": "string (max 60 chars)"
}
```

---

## Backend Guarantees

The backend guarantees the following invariants for every successful response:

| Field | Guarantee |
|-------|-----------|
| All fields | Non-null (defaults applied on pipeline failure) |
| `primary_emotion` | Always from the 7-item taxonomy |
| `intensity` | Always integer in range 1-10 |
| `confidence` | Always float in range 0.0-1.0 |
| `secondary_emotion` | `null` or from the 7-item taxonomy |
| `recommendations` | Always contains 1-3 items |
| `recommendations[*].activity_type` | Always from the allowed activity types |
| `scenario_type` | Always from the 8 defined scenario types |
| `motivation_message` | Max 60 characters, no coercion language |
| `raw_labels_matched` | Non-empty list |
| `matched_rules` | Non-empty list |

**On pipeline failure:** The backend returns a response with default values that satisfy all the above constraints. The frontend never receives a partially-filled or schema-invalid response.

---

## Stability Requirements

### Field Name Stability
- Field names are stable across minor versions. No breaking renames without a major version bump.
- If a field is deprecated, it continues to be returned as `null` for at least one version before removal.

### No New Required Fields
- No new required fields are added without a version bump and frontend coordination.
- Optional fields may be added freely (frontend ignores unknown fields).

### Response Shape Consistency
- The response shape matches the TypeScript interfaces defined in `go_now_frontend/src/services/apiService.ts`.
- Any backend schema change must be reflected in the TypeScript types before release.

### Version Field
- When versioning is fully implemented, the response includes `schema_version` for frontend compatibility checks.

---

## TypeScript Interface Alignment

The frontend defines its response types in `go_now_frontend/src/services/apiService.ts`. The backend `AnalyzeResponse` schema must produce JSON that satisfies these TypeScript interfaces exactly.

**Verification:** Contract tests validate that the backend response serializes to the shape expected by the frontend types.
