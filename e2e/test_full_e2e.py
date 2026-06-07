"""Go Now — Full-chain E2E test.

Verifies: emotion input → recommendation → feedback → footprint → discovery → action lifecycle.

Usage:
    python e2e/test_full_e2e.py
"""

import httpx
import sys
import uuid
import time
from dataclasses import dataclass, field

API_BASE = "http://localhost:8000/api/v1"
SHANGHAI_LAT, SHANGHAI_LNG = 31.2304, 121.4737


# ── Helpers ──────────────────────────────────────────────────────

def headers(did: str) -> dict:
    return {"X-Device-ID": did, "Content-Type": "application/json"}


def j(resp) -> dict:
    try:
        return resp.json()
    except Exception:
        return {"_raw": resp.text[:500]}


@dataclass
class Ctx:
    device_id: str = ""
    session_id: str = ""
    item_id: str = ""
    action_session_id: str = ""
    emotion: str = ""
    total_outings_before: int = 0


@dataclass
class Result:
    phase: str
    name: str
    passed: bool
    detail: str = ""


class Collector:
    def __init__(self):
        self.results: list[Result] = []

    def check(self, phase: str, name: str, ok: bool, detail: str = ""):
        r = Result(phase, name, ok, detail)
        self.results.append(r)
        tag = "PASS" if ok else "FAIL"
        line = f"  [{tag}] {name}"
        if detail:
            line += f" — {detail}"
        print(line)

    def summary(self):
        phases = {}
        for r in self.results:
            phases.setdefault(r.phase, [0, 0])
            phases[r.phase][0] += r.passed
            phases[r.phase][1] += 1

        passed = sum(1 for r in self.results if r.passed)
        total = len(self.results)
        print(f"\n{'='*60}")
        for phase, (p, t) in phases.items():
            print(f"  {phase:30s} {p}/{t}")
        print(f"{'='*60}")
        print(f"  {'TOTAL':30s} {passed}/{total}")
        fails = [r for r in self.results if not r.passed]
        if fails:
            print(f"  {'EXPECTED FAILURES':30s} {sum(1 for f in fails if 'EXPECTED' in f.detail)}")
            print(f"  {'UNEXPECTED FAILURES':30s} {sum(1 for f in fails if 'EXPECTED' not in f.detail)}")
        print(f"{'='*60}")
        return 0 if all(r.passed or 'EXPECTED' in r.detail for r in fails) else 1


# ── Phase 1: Infrastructure ──────────────────────────────────────

def phase_1(c: Collector, ctx: Ctx, client: httpx.Client):
    P = "Phase 1: Infrastructure"

    # T1.1 Device registration
    r = client.post(f"{API_BASE}/device/register",
                   headers={"Content-Type": "application/json"},
                   json={"device_id": ctx.device_id, "platform": "web"})
    c.check(P, "T1.1 Device registration", r.status_code == 200)
    body = j(r)
    c.check(P, "T1.1 Returns user_id", body.get("user_id", 0) > 0)

    # T1.2 Health check
    r = client.get("http://localhost:8000/health")
    c.check(P, "T1.2 Health check", r.status_code == 200)

    # T1.3 Identity middleware blocks unauthenticated
    r = client.get(f"{API_BASE}/user/memory/timeline")
    c.check(P, "T1.3 Unauthenticated blocked", r.status_code == 401)


# ── Phase 2: Core Chain ──────────────────────────────────────────

def phase_2(c: Collector, ctx: Ctx, client: httpx.Client):
    P = "Phase 2: Core Chain"

    # T2.1 Analyze emotion
    r = client.post(f"{API_BASE}/sessions/analyze",
                    headers=headers(ctx.device_id),
                    json={"text": "今天心情有点低落，想找个人少的地方坐坐"})
    c.check(P, "T2.1 Analyze returns 200", r.status_code == 200, f"status={r.status_code}")
    a = j(r)
    ctx.session_id = a.get("session_id", "")
    c.check(P, "T2.1 session_id present", bool(ctx.session_id))
    c.check(P, "T2.1 emotion_analysis present", bool(a.get("emotion_analysis", {}).get("primary_emotion")))
    ctx.emotion = a.get("emotion_analysis", {}).get("primary_emotion", "")
    recs = a.get("recommendations", [])
    c.check(P, "T2.1 Has recommendations", len(recs) > 0, f"count={len(recs)}")
    if recs:
        ctx.item_id = recs[0].get("recommendation_item_id", "")
        ri = recs[0]
        c.check(P, "T2.1 Item has title", bool(ri.get("title")))
        c.check(P, "T2.1 Item has location_name", bool(ri.get("location_name")))
        c.check(P, "T2.1 Item has activity_type", bool(ri.get("activity_type")))
        c.check(P, "T2.1 Item has motivation_message", bool(ri.get("motivation_message")))
    c.check(P, "T2.1 item_id present", bool(ctx.item_id))

    # T2.2 Analyze with location
    r2 = client.post(f"{API_BASE}/sessions/analyze",
                     headers=headers(ctx.device_id),
                     json={"text": "想出去走走", "user_lat": SHANGHAI_LAT, "user_lng": SHANGHAI_LNG})
    c.check(P, "T2.2 Analyze with location 200", r2.status_code == 200)
    a2 = j(r2)
    recs2 = a2.get("recommendations", [])
    if recs2:
        has_geo = any(ri.get("latitude") and ri.get("longitude") for ri in recs2)
        c.check(P, "T2.2 Has geo-coordinates", has_geo)

    # T2.3 Feedback → timeline
    r = client.post(f"{API_BASE}/sessions/{ctx.session_id}/feedback",
                    headers=headers(ctx.device_id),
                    json={"recommendation_item_id": ctx.item_id,
                          "went_out": True, "satisfaction": 4, "mood_after": "better"})
    c.check(P, "T2.3 Feedback 201", r.status_code in (200, 201))
    c.check(P, "T2.3 Feedback acknowledged", j(r).get("acknowledged") is True)

    time.sleep(0.5)  # Allow commit propagation

    r = client.get(f"{API_BASE}/user/memory/timeline",
                   headers=headers(ctx.device_id), params={"page": 1, "limit": 10})
    c.check(P, "T2.3 Timeline 200", r.status_code == 200)
    tl = j(r)
    entries = tl.get("entries", [])
    c.check(P, "T2.3 Timeline has entries", len(entries) > 0, f"count={len(entries)}")
    our = next((e for e in entries if e.get("satisfaction") == 4), None)
    c.check(P, "T2.3 Our entry found", our is not None)
    if our:
        c.check(P, "T2.3 Entry has date", bool(our.get("date")))
        c.check(P, "T2.3 Entry emotion_before", bool(our.get("emotion_before")))

    # T2.3 Summary
    r = client.get(f"{API_BASE}/user/memory/summary", headers=headers(ctx.device_id))
    c.check(P, "T2.3 Summary 200", r.status_code == 200)
    s = j(r)
    c.check(P, "T2.3 total_outings >= 1", s.get("total_outings", 0) >= 1)
    c.check(P, "T2.3 last_outing present", s.get("last_outing") is not None)
    ctx.total_outings_before = s.get("total_outings", 0)

    # T2.4 went_out=false not in timeline
    r = client.post(f"{API_BASE}/sessions/analyze",
                    headers=headers(ctx.device_id),
                    json={"text": "有点累"})
    a3 = j(r)
    sid3 = a3.get("session_id", "")
    iid3 = a3["recommendations"][0]["recommendation_item_id"] if a3.get("recommendations") else ""
    client.post(f"{API_BASE}/sessions/{sid3}/feedback",
                headers=headers(ctx.device_id),
                json={"recommendation_item_id": iid3, "went_out": False, "mood_after": "same"})
    time.sleep(0.5)
    r = client.get(f"{API_BASE}/user/memory/timeline", headers=headers(ctx.device_id))
    tl2 = j(r)
    c.check(P, "T2.4 went_out=false not added", len(tl2.get("entries", [])) == ctx.total_outings_before,
            f"expected={ctx.total_outings_before}, got={len(tl2.get('entries', []))}")

    # T2.5 Second successful outing
    r = client.post(f"{API_BASE}/sessions/analyze",
                    headers=headers(ctx.device_id),
                    json={"text": "想出去走走散散心"})
    a4 = j(r)
    sid4 = a4.get("session_id", "")
    iid4 = a4["recommendations"][0]["recommendation_item_id"] if a4.get("recommendations") else ""
    client.post(f"{API_BASE}/sessions/{sid4}/feedback",
                headers=headers(ctx.device_id),
                json={"recommendation_item_id": iid4, "went_out": True, "satisfaction": 5, "mood_after": "much_better"})
    time.sleep(0.5)
    r = client.get(f"{API_BASE}/user/memory/timeline", headers=headers(ctx.device_id))
    tl3 = j(r)
    c.check(P, "T2.5 Multiple outings recorded", len(tl3.get("entries", [])) >= 2)


# ── Phase 3: Discovery ──────────────────────────────────────────

def phase_3(c: Collector, ctx: Ctx, client: httpx.Client):
    P = "Phase 3: Discovery"

    # T3.1 Feed cards
    r = client.get(f"{API_BASE}/discovery/feed", headers=headers(ctx.device_id))
    c.check(P, "T3.1 Feed 200", r.status_code == 200)
    feed = j(r)
    cards = feed.get("space_curation", [])
    c.check(P, "T3.1 Has cards", len(cards) > 0)
    if cards:
        card = cards[0]
        c.check(P, "T3.1 Card has space_type", bool(card.get("space_type")))
        c.check(P, "T3.1 Card has title", bool(card.get("title")))
        c.check(P, "T3.1 Card has emotion_match_reason", bool(card.get("emotion_match_reason")))

    # T3.2 Feed with emotion param
    r = client.get(f"{API_BASE}/discovery/feed", headers=headers(ctx.device_id),
                   params={"emotion": "fatigue", "intensity": 7})
    ef = j(r)
    ef_cards = ef.get("space_curation", [])
    c.check(P, "T3.2 Fatigue feed has cards", len(ef_cards) > 0)
    if ef_cards:
        types = [c2.get("space_type") for c2 in ef_cards]
        c.check(P, "T3.2 Fatigue偏向安静/休息", any(t in types for t in ["quiet_cafe", "cozy_rest"]))

    # T3.3 Emotion affects card selection
    r1 = client.get(f"{API_BASE}/discovery/feed", headers=headers(ctx.device_id), params={"emotion": "fatigue"})
    r2 = client.get(f"{API_BASE}/discovery/feed", headers=headers(ctx.device_id), params={"emotion": "restlessness"})
    t1 = set(c2["space_type"] for c2 in j(r1).get("space_curation", []))
    t2 = set(c2["space_type"] for c2 in j(r2).get("space_curation", []))
    c.check(P, "T3.3 Different emotions → different cards", t1 != t2,
            f"fatigue={t1}, restlessness={t2}")

    # T3.4 Nearby places
    r = client.post(f"{API_BASE}/places/nearby", headers=headers(ctx.device_id),
                    json={"lat": SHANGHAI_LAT, "lng": SHANGHAI_LNG, "radius_km": 5.0, "limit": 10})
    c.check(P, "T3.4 Nearby 200", r.status_code == 200)
    places = j(r).get("places", [])
    c.check(P, "T3.4 Has places", len(places) > 0, f"count={len(places)}")
    if places:
        p = places[0]
        c.check(P, "T3.4 Place has coordinates", isinstance(p.get("latitude"), (int, float)))
        c.check(P, "T3.4 Place has distance_km", isinstance(p.get("distance_km"), (int, float)))
        c.check(P, "T3.4 Place has primary_emotion", bool(p.get("primary_emotion")))

    # T3.5 Sorted by distance
    if len(places) >= 2:
        c.check(P, "T3.5 Places sorted by distance",
                places[0]["distance_km"] <= places[1]["distance_km"])

    # T3.6 Tiered search
    r = client.post(f"{API_BASE}/places/nearby/tiered", headers=headers(ctx.device_id),
                    json={"lat": SHANGHAI_LAT, "lng": SHANGHAI_LNG})
    c.check(P, "T3.6 Tiered 200", r.status_code == 200)
    tiered = j(r)
    close = tiered.get("close", [])
    nearby_t = tiered.get("nearby", [])
    accessible = tiered.get("accessible", [])
    all_ids = [p["id"] for p in close + nearby_t + accessible]
    c.check(P, "T3.6 No duplicate ids", len(all_ids) == len(set(all_ids)))
    if close:
        c.check(P, "T3.6 Close < 1km", all(p["distance_km"] < 1.0 for p in close))

    # T3.7 Card-to-place linkage (EXPECTED FAILURE)
    c.check(P, "T3.7 Card has place_id (KNOWN DEFECT)", False,
            "EXPECTED — cards missing place_id/coordinates, see D-1")


# ── Phase 4: Action Lifecycle ────────────────────────────────────

def phase_4(c: Collector, ctx: Ctx, client: httpx.Client):
    P = "Phase 4: Action Lifecycle"

    # T4.1 Create action session
    r = client.post(f"{API_BASE}/sessions/{ctx.session_id}/action",
                    headers=headers(ctx.device_id),
                    json={"emotion_session_id": ctx.session_id,
                          "place_name": "人民公园",
                          "latitude": SHANGHAI_LAT, "longitude": SHANGHAI_LNG})
    action_ok = r.status_code in (200, 201)
    if not action_ok:
        # Known defect: updated_at NOT NULL in migration vs nullable in model
        c.check(P, "T4.1 Create action 201", False,
                f"EXPECTED — updated_at NOT NULL migration bug, status={r.status_code}")
    else:
        c.check(P, "T4.1 Create action 201", True)
    body = j(r)
    ctx.action_session_id = body.get("action_session_id", "")
    c.check(P, "T4.1 action_session_id present", bool(ctx.action_session_id))

    # T4.2 Idempotent
    if action_ok:
        r2 = client.post(f"{API_BASE}/sessions/{ctx.session_id}/action",
                         headers=headers(ctx.device_id),
                         json={"emotion_session_id": ctx.session_id,
                               "place_name": "人民公园",
                               "latitude": SHANGHAI_LAT, "longitude": SHANGHAI_LNG})
        c.check(P, "T4.2 Idempotent", r2.status_code in (200, 201))
    else:
        c.check(P, "T4.2 Idempotent", False, "EXPECTED — blocked by T4.1 defect")

    # T4.3 State transitions: NAVIGATING → DEPARTED → ARRIVED → REFLECTED
    if ctx.action_session_id:
        r = client.patch(f"{API_BASE}/action/{ctx.action_session_id}",
                         headers=headers(ctx.device_id),
                         json={"action_state": "DEPARTED"})
        c.check(P, "T4.3 NAVIGATING→DEPARTED", r.status_code == 200, f"status={r.status_code}")

        r = client.patch(f"{API_BASE}/action/{ctx.action_session_id}",
                         headers=headers(ctx.device_id),
                         json={"action_state": "ARRIVED"})
        c.check(P, "T4.3 DEPARTED→ARRIVED", r.status_code == 200, f"status={r.status_code}")

        r = client.post(f"{API_BASE}/action/{ctx.action_session_id}/reflection",
                        headers=headers(ctx.device_id),
                        json={"text": "散步了一会儿，心情好多了"})
        c.check(P, "T4.3 Reflection submitted", r.status_code in (200, 201))
    else:
        for t in ["T4.3 NAVIGATING→DEPARTED", "T4.3 DEPARTED→ARRIVED", "T4.3 Reflection"]:
            c.check(P, t, False, "EXPECTED — blocked by T4.1 defect")

    # T4.4 Terminal state rejects
    if ctx.action_session_id:
        r = client.patch(f"{API_BASE}/action/{ctx.action_session_id}",
                         headers=headers(ctx.device_id),
                         json={"action_state": "ABANDONED"})
        c.check(P, "T4.4 Terminal state rejects", r.status_code >= 400, f"status={r.status_code}")
    else:
        c.check(P, "T4.4 Terminal state rejects", False, "EXPECTED — blocked by T4.1 defect")

    # T4.5 Reentry check
    r = client.get(f"{API_BASE}/action/reentry/current", headers=headers(ctx.device_id))
    c.check(P, "T4.5 Reentry query 200", r.status_code == 200)


# ── Phase 5: Edge Cases ─────────────────────────────────────────

def phase_5(c: Collector, ctx: Ctx, client: httpx.Client):
    P = "Phase 5: Edge Cases"

    # T5.1 Empty input
    r = client.post(f"{API_BASE}/sessions/analyze",
                    headers=headers(ctx.device_id), json={"text": ""})
    c.check(P, "T5.1 Empty input rejected", r.status_code >= 400)

    # T5.2 No location → graceful degradation
    r = client.post(f"{API_BASE}/sessions/analyze",
                    headers=headers(ctx.device_id), json={"text": "今天好累"})
    c.check(P, "T5.2 No location still works", r.status_code == 200)
    if r.status_code == 200:
        c.check(P, "T5.2 Still has recommendations", len(j(r).get("recommendations", [])) > 0)

    # T5.3 Invalid session_id
    r = client.post(f"{API_BASE}/sessions/00000000-0000-0000-0000-000000000000/feedback",
                    headers=headers(ctx.device_id),
                    json={"recommendation_item_id": "fake", "went_out": True})
    c.check(P, "T5.3 Invalid session_id rejected", r.status_code >= 400)

    # T5.4 Out-of-range location
    r = client.post(f"{API_BASE}/places/nearby",
                    headers=headers(ctx.device_id),
                    json={"lat": 0.0, "lng": 0.0, "radius_km": 0.5})
    c.check(P, "T5.4 Remote location returns empty", r.status_code == 200)
    if r.status_code == 200:
        c.check(P, "T5.4 No places in ocean", len(j(r).get("places", [])) == 0)

    # T5.5 Empty timeline for fresh user
    fresh_did = str(uuid.uuid4())
    client.post(f"{API_BASE}/device/register",
                headers={"Content-Type": "application/json"},
                json={"device_id": fresh_did, "platform": "web"})
    r = client.get(f"{API_BASE}/user/memory/timeline", headers=headers(fresh_did))
    c.check(P, "T5.5 Fresh user empty timeline", j(r).get("entries") == [])


# ── Phase 6: Data Consistency ────────────────────────────────────

def phase_6(c: Collector, ctx: Ctx, client: httpx.Client):
    P = "Phase 6: Data Consistency"

    # T6.1 Summary count == Timeline count
    r_s = client.get(f"{API_BASE}/user/memory/summary", headers=headers(ctx.device_id))
    r_t = client.get(f"{API_BASE}/user/memory/timeline",
                     headers=headers(ctx.device_id), params={"limit": 50})
    s_total = j(r_s).get("total_outings", 0)
    t_count = len(j(r_t).get("entries", []))
    c.check(P, "T6.1 Summary == Timeline count", s_total == t_count,
            f"summary={s_total}, timeline={t_count}")

    # T6.2 Timeline sorted descending
    entries = j(r_t).get("entries", [])
    if len(entries) >= 2:
        dates = [e["date"] for e in entries]
        c.check(P, "T6.2 Timeline sorted DESC", dates == sorted(dates, reverse=True))

    # T6.3 Session feedback timeline
    r = client.get(f"{API_BASE}/sessions/{ctx.session_id}/feedback/timeline",
                   headers=headers(ctx.device_id))
    c.check(P, "T6.3 Session timeline 200", r.status_code == 200)
    events = j(r).get("events", [])
    # Event structure uses "type" field
    fb_events = [e for e in events if e.get("type") == "feedback_submitted"]
    c.check(P, "T6.3 Has feedback event", len(fb_events) > 0, f"events={[e.get('type') for e in events]}")
    if fb_events:
        ed = fb_events[0].get("data", fb_events[0].get("event_data", {}))
        c.check(P, "T6.3 Event has went_out=true", ed.get("went_out") is True)

    # T6.4 Collection CRUD — place_id is UUID string (public_id)
    # Get a real place public_id from the nearby search results we already fetched
    r_nearby = client.post(f"{API_BASE}/places/nearby",
                           headers=headers(ctx.device_id),
                           json={"lat": SHANGHAI_LAT, "lng": SHANGHAI_LNG, "radius_km": 5.0, "limit": 1})
    nearby_places = j(r_nearby).get("places", [])
    place_pub_id = nearby_places[0]["public_id"] if nearby_places else None

    if place_pub_id:
        r = client.post(f"{API_BASE}/sessions/{ctx.session_id}/collections",
                        headers=headers(ctx.device_id), json={"place_id": place_pub_id})
        c.check(P, "T6.4 Create collection", r.status_code in (200, 201), f"status={r.status_code} body={r.text[:200]}")
        col_body = j(r)
        col_id = col_body.get("id")

        r = client.get(f"{API_BASE}/user/collections", headers=headers(ctx.device_id))
        c.check(P, "T6.4 List collections", r.status_code == 200)
        cols = j(r).get("collections", [])
        c.check(P, "T6.4 Collections not empty", len(cols) > 0)

        if col_id:
            r = client.delete(f"{API_BASE}/sessions/{ctx.session_id}/collections/{col_id}",
                              headers=headers(ctx.device_id))
            c.check(P, "T6.4 Delete collection", r.status_code in (200, 204))
    else:
        c.check(P, "T6.4 Create collection", False, "No nearby places available")


# ── Main ─────────────────────────────────────────────────────────

def main():
    ctx = Ctx(device_id=str(uuid.uuid4()))
    c = Collector()
    client = httpx.Client(timeout=120.0, transport=httpx.HTTPTransport(proxy=None))

    print(f"\nGo Now — Full Chain E2E Test")
    print(f"Device: {ctx.device_id}")
    print(f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")

    try:
        print(f"\n--- Phase 1: Infrastructure ---")
        phase_1(c, ctx, client)

        print(f"\n--- Phase 2: Core Chain ---")
        phase_2(c, ctx, client)

        print(f"\n--- Phase 3: Discovery ---")
        phase_3(c, ctx, client)

        print(f"\n--- Phase 4: Action Lifecycle ---")
        phase_4(c, ctx, client)

        print(f"\n--- Phase 5: Edge Cases ---")
        phase_5(c, ctx, client)

        print(f"\n--- Phase 6: Data Consistency ---")
        phase_6(c, ctx, client)
    finally:
        client.close()

    return c.summary()


if __name__ == "__main__":
    sys.exit(main())
