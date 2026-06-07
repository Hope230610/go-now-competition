"""E2E test: emotion analysis → feedback → footprint timeline.

Verifies that a completed outing appears in the memory timeline.
Uses httpx to call the running backend API directly.
"""

import httpx
import sys
import uuid

API_BASE = "http://localhost:8000/api/v1"


def make_headers(device_id: str) -> dict:
    return {
        "X-Device-ID": device_id,
        "Content-Type": "application/json",
    }


def safe_json(response) -> dict:
    """Parse JSON safely, return empty dict on failure."""
    try:
        return response.json()
    except Exception:
        return {"_parse_error": True, "_raw": response.text[:500]}


def run_test():
    device_id = str(uuid.uuid4())
    # Disable proxy for localhost — system proxy returns 503 for local requests
    client = httpx.Client(
        timeout=120.0,
        transport=httpx.HTTPTransport(proxy=None),
    )
    passed = 0
    failed = 0
    errors = []

    def check(name: str, condition: bool, detail: str = ""):
        nonlocal passed, failed
        if condition:
            passed += 1
            print(f"  [PASS] {name}")
        else:
            failed += 1
            msg = f"  [FAIL] {name}"
            if detail:
                msg += f" — {detail}"
            print(msg)
            errors.append(name)

    # --- Register device ---
    print(f"\n[Setup] Registering device: {device_id}")
    reg = client.post(
        f"{API_BASE}/device/register",
        headers=make_headers(device_id),
        json={"device_id": device_id, "platform": "web"},
    )
    check("Device registration", reg.status_code in (200, 201), f"status={reg.status_code}")

    # === TEST 1: Empty timeline for fresh user ===
    print("\n[Test 1] Empty timeline for fresh user")
    tl = client.get(
        f"{API_BASE}/user/memory/timeline",
        headers=make_headers(device_id),
        params={"page": 1, "limit": 10},
    )
    check("Timeline GET 200", tl.status_code == 200, f"status={tl.status_code}")
    body = safe_json(tl)
    check("Timeline entries empty", body.get("entries", []) == [], f"entries={body.get('entries')}")
    check("has_more is false", body.get("has_more") is False)

    # === TEST 2: Analyze → Feedback → Timeline (full chain) ===
    print("\n[Test 2] Full chain: analyze → feedback → timeline")

    # 2a. Analyze emotion
    analyze = client.post(
        f"{API_BASE}/sessions/analyze",
        headers=make_headers(device_id),
        json={"text": "今天心情有点低落，想找个人少的地方坐坐"},
    )
    check("Analyze 200", analyze.status_code == 200, f"status={analyze.status_code}, body={analyze.text[:300]}")
    a_body = safe_json(analyze)
    session_id = a_body.get("session_id", "")
    check("session_id present", bool(session_id))

    recommendations = a_body.get("recommendations", [])
    check("Has recommendations", len(recommendations) > 0, f"count={len(recommendations)}")

    item_id = recommendations[0].get("recommendation_item_id", "") if recommendations else ""
    check("item_id present", bool(item_id))

    emotion = a_body.get("emotion_analysis", {}).get("primary_emotion", "")
    check("emotion_analysis present", bool(emotion), f"emotion={emotion}")

    print(f"    session_id = {session_id}")
    print(f"    item_id    = {item_id}")
    print(f"    emotion    = {emotion}")

    # 2b. Submit feedback (went_out=true)
    feedback = client.post(
        f"{API_BASE}/sessions/{session_id}/feedback",
        headers=make_headers(device_id),
        json={
            "recommendation_item_id": item_id,
            "went_out": True,
            "satisfaction": 4,
            "mood_after": "better",
        },
    )
    check("Feedback 200", feedback.status_code in (200, 201), f"status={feedback.status_code}, body={feedback.text[:200]}")
    fb_body = safe_json(feedback)
    check("Feedback acknowledged", fb_body.get("acknowledged") is True)

    # 2c. Query timeline after feedback
    tl2 = client.get(
        f"{API_BASE}/user/memory/timeline",
        headers=make_headers(device_id),
        params={"page": 1, "limit": 10},
    )
    check("Timeline after feedback 200", tl2.status_code == 200)
    tl2_body = safe_json(tl2)
    entries = tl2_body.get("entries", [])
    check("Timeline has entries", len(entries) > 0, f"count={len(entries)}")

    # Find our entry
    our_entry = None
    for e in entries:
        if e.get("satisfaction") == 4 and e.get("mood_after") == "better":
            our_entry = e
            break

    check("Our entry found in timeline", our_entry is not None, f"entries={entries}")

    if our_entry:
        check("Entry has date", bool(our_entry.get("date")))
        check("Entry has emotion_before", bool(our_entry.get("emotion_before")),
              f"emotion_before={our_entry.get('emotion_before')}")
        check("Entry satisfaction=4", our_entry.get("satisfaction") == 4)
        check("Entry mood_after=better", our_entry.get("mood_after") == "better")
        print(f"    Entry: {our_entry}")

    # === TEST 3: went_out=false should NOT appear ===
    print("\n[Test 3] went_out=false should not appear in timeline")

    analyze3 = client.post(
        f"{API_BASE}/sessions/analyze",
        headers=make_headers(device_id),
        json={"text": "有点累，不太想出门"},
    )
    check("Analyze 3 200", analyze3.status_code == 200)
    a3 = safe_json(analyze3)
    sid3 = a3.get("session_id", "")
    iid3 = a3["recommendations"][0]["recommendation_item_id"] if a3.get("recommendations") else ""

    feedback3 = client.post(
        f"{API_BASE}/sessions/{sid3}/feedback",
        headers=make_headers(device_id),
        json={
            "recommendation_item_id": iid3,
            "went_out": False,
            "mood_after": "same",
        },
    )
    check("Feedback 3 200", feedback3.status_code in (200, 201))

    # Count entries — should still be 1 (only the went_out=true one)
    tl3 = client.get(
        f"{API_BASE}/user/memory/timeline",
        headers=make_headers(device_id),
        params={"page": 1, "limit": 10},
    )
    tl3_body = safe_json(tl3)
    entries3 = tl3_body.get("entries", [])
    check("Only 1 entry (went_out=false excluded)", len(entries3) == 1,
          f"count={len(entries3)}, entries={entries3}")

    # === TEST 4: Summary reflects outing count ===
    print("\n[Test 4] Summary reflects outing count")
    summary = client.get(
        f"{API_BASE}/user/memory/summary",
        headers=make_headers(device_id),
    )
    check("Summary 200", summary.status_code == 200)
    s_body = safe_json(summary)
    check("total_outings = 1", s_body.get("total_outings") == 1,
          f"total_outings={s_body.get('total_outings')}")
    check("last_outing present", s_body.get("last_outing") is not None)
    if s_body.get("last_outing"):
        check("last_outing.satisfaction = 4", s_body["last_outing"].get("satisfaction") == 4)
        check("last_outing.mood_after = better", s_body["last_outing"].get("mood_after") == "better")

    # === SUMMARY ===
    client.close()
    total = passed + failed
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed, {failed} failed")
    if errors:
        print(f"Failed: {', '.join(errors)}")
    print(f"{'='*50}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(run_test())
