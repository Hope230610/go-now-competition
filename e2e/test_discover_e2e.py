"""E2E test: Discover page cards → nearby place navigation.

Tests whether the discovery feed cards can link to real nearby locations.
Uses httpx to call the running backend API directly.

Chain: GET /discovery/feed → POST /places/nearby → card-to-place linkage check
"""

import httpx
import sys
import uuid

API_BASE = "http://localhost:8000/api/v1"

# Shanghai city center coordinates for testing
SHANGHAI_LAT = 31.2304
SHANGHAI_LNG = 121.4737


def make_headers(device_id: str) -> dict:
    return {
        "X-Device-ID": device_id,
        "Content-Type": "application/json",
    }


def safe_json(response) -> dict:
    try:
        return response.json()
    except Exception:
        return {"_parse_error": True, "_raw": response.text[:500]}


def run_test():
    device_id = str(uuid.uuid4())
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

    # --- Setup ---
    print(f"\n[Setup] Registering device: {device_id}")
    reg = client.post(
        f"{API_BASE}/device/register",
        headers={"Content-Type": "application/json"},
        json={"device_id": device_id, "platform": "web"},
    )
    check("Device registration", reg.status_code in (200, 201))

    # === TEST 1: Discovery feed returns valid cards ===
    print("\n[Test 1] Discovery feed returns valid cards")
    feed_res = client.get(
        f"{API_BASE}/discovery/feed",
        headers=make_headers(device_id),
    )
    check("Feed GET 200", feed_res.status_code == 200, f"status={feed_res.status_code}")
    feed = safe_json(feed_res)

    cards = feed.get("space_curation", [])
    check("Has space_curation cards", len(cards) > 0, f"count={len(cards)}")

    # Verify card structure
    for i, card in enumerate(cards[:3]):
        check(f"Card[{i}] has space_type", bool(card.get("space_type")), f"card={card}")
        check(f"Card[{i}] has title", bool(card.get("title")))
        check(f"Card[{i}] has emotion_match_reason", bool(card.get("emotion_match_reason")))
        check(f"Card[{i}] has tags", isinstance(card.get("tags"), list) and len(card.get("tags", [])) > 0)

    # Key check: do cards have place_id and coordinates?
    cards_with_place_id = [c for c in cards if c.get("place_id") is not None]
    cards_with_coords = [c for c in cards if c.get("coordinates") is not None]
    print(f"    Cards with place_id: {len(cards_with_place_id)}/{len(cards)}")
    print(f"    Cards with coordinates: {len(cards_with_coords)}/{len(cards)}")

    # === TEST 2: Nearby places API returns real places ===
    print("\n[Test 2] Nearby places API returns real places with coordinates")
    nearby_res = client.post(
        f"{API_BASE}/places/nearby",
        headers=make_headers(device_id),
        json={
            "lat": SHANGHAI_LAT,
            "lng": SHANGHAI_LNG,
            "radius_km": 5.0,
            "limit": 20,
        },
    )
    check("Nearby POST 200", nearby_res.status_code == 200, f"status={nearby_res.status_code}")
    nearby = safe_json(nearby_res)
    places = nearby.get("places", [])
    check("Has nearby places", len(places) > 0, f"count={len(places)}")

    # Verify place structure
    if places:
        p = places[0]
        check("Place has id", isinstance(p.get("id"), int))
        check("Place has name", bool(p.get("name")))
        check("Place has latitude", isinstance(p.get("latitude"), (int, float)))
        check("Place has longitude", isinstance(p.get("longitude"), (int, float)))
        check("Place has distance_km", isinstance(p.get("distance_km"), (int, float)))
        check("Place has place_type", bool(p.get("place_type")))
        check("Place has primary_emotion", bool(p.get("primary_emotion")))
        check("Place has emotion_reason", bool(p.get("emotion_reason")))

    # Print place types for analysis
    place_types = set(p.get("place_type", "") for p in places)
    place_emotions = set(p.get("primary_emotion", "") for p in places if p.get("primary_emotion"))
    print(f"    Place types: {place_types}")
    print(f"    Place emotions: {place_emotions}")
    for p in places[:3]:
        print(f"    - {p.get('name')} ({p.get('place_type')}) "
              f"emotion={p.get('primary_emotion')} "
              f"dist={p.get('distance_km', 0):.1f}km")

    # === TEST 3: Card-to-place linkage analysis ===
    print("\n[Test 3] Card-to-place linkage analysis")

    # Check if any card has a place_id that matches a nearby place
    if cards_with_place_id and places:
        place_ids = {p["id"] for p in places}
        linked_cards = [c for c in cards_with_place_id if c["place_id"] in place_ids]
        unlinked_cards = [c for c in cards_with_place_id if c["place_id"] not in place_ids]
        print(f"    Cards linked to nearby places: {len(linked_cards)}/{len(cards_with_place_id)}")
        print(f"    Cards with orphan place_ids: {len(unlinked_cards)}/{len(cards_with_place_id)}")
        check("At least some cards link to real places", len(linked_cards) > 0,
              f"linked={len(linked_cards)}, unlinked={len(unlinked_cards)}")
    else:
        if not cards_with_place_id:
            print("    ** No cards have place_id — cards are not linked to real places **")
            check("Cards have place_id for navigation", False,
                  "All cards missing place_id — card click cannot navigate to a real location")
        else:
            check("Nearby places available for linkage", False, "No nearby places returned")

    # Check if card space_type corresponds to nearby place place_type
    card_types = set(c.get("space_type", "") for c in cards)
    print(f"    Card space_types: {card_types}")
    print(f"    Nearby place_types: {place_types}")

    # Map archetype space_types to likely place_types
    ARCHETYPE_TO_PLACE_TYPE = {
        "quiet_cafe": {"coffee_shop", "cafe"},
        "slow_walk": {"park", "scenic_area"},
        "cozy_rest": {"hotel", "guesthouse"},
        "social_hub": {"restaurant", "bar"},
        "active_outdoor": {"park", "scenic_area", "gym"},
        "cultural_exploration": {"museum", "library", "gallery"},
    }

    matched_archetypes = set()
    for arch in card_types:
        expected_place_types = ARCHETYPE_TO_PLACE_TYPE.get(arch, set())
        actual_matches = expected_place_types & place_types
        if actual_matches:
            matched_archetypes.add(arch)
            print(f"    Archetype '{arch}' → can match place_types: {actual_matches}")
        else:
            print(f"    Archetype '{arch}' → NO matching place_type in nearby results")

    if card_types:
        check("Some card archetypes have matching nearby places",
              len(matched_archetypes) > 0,
              f"matched={matched_archetypes}, card_types={card_types}, place_types={place_types}")

    # === TEST 4: Tiered nearby search ===
    print("\n[Test 4] Tiered nearby search (close/nearby/accessible)")
    tiered_res = client.post(
        f"{API_BASE}/places/nearby/tiered",
        headers=make_headers(device_id),
        json={
            "lat": SHANGHAI_LAT,
            "lng": SHANGHAI_LNG,
        },
    )
    check("Tiered POST 200", tiered_res.status_code == 200, f"status={tiered_res.status_code}")
    tiered = safe_json(tiered_res)

    close_places = tiered.get("close", [])
    nearby_places = tiered.get("nearby", [])
    accessible_places = tiered.get("accessible", [])
    total_tiered = len(close_places) + len(nearby_places) + len(accessible_places)
    print(f"    Close (<1km): {len(close_places)}")
    print(f"    Nearby (1-3km): {len(nearby_places)}")
    print(f"    Accessible (3-5km): {len(accessible_places)}")
    check("Tiered search returns places", total_tiered > 0, f"total={total_tiered}")

    # All tiered places should have coordinates
    all_tiered = close_places + nearby_places + accessible_places
    places_with_coords = [p for p in all_tiered
                          if isinstance(p.get("latitude"), (int, float))
                          and isinstance(p.get("longitude"), (int, float))]
    check("All tiered places have coordinates",
          len(places_with_coords) == total_tiered,
          f"with_coords={len(places_with_coords)}/{total_tiered}")

    # === TEST 5: Feed with emotion param → cards reflect emotion ===
    print("\n[Test 5] Feed with emotion param affects card selection")
    for emotion in ["fatigue", "restlessness", "stress"]:
        emo_feed = client.get(
            f"{API_BASE}/discovery/feed",
            headers=make_headers(device_id),
            params={"emotion": emotion, "intensity": 7},
        )
        emo_body = safe_json(emo_feed)
        emo_cards = emo_body.get("space_curation", [])
        if emo_cards:
            card_types_str = [c.get("space_type") for c in emo_cards]
            print(f"    emotion={emotion} → card types: {card_types_str}")
        check(f"Feed emotion={emotion} returns cards", len(emo_cards) > 0,
              f"count={len(emo_cards)}")

    # === TEST 6: Nearby search with emotion filter ===
    print("\n[Test 6] Nearby search with emotion filter")
    for emotion in ["quiet", "relaxing"]:
        emo_nearby = client.post(
            f"{API_BASE}/places/nearby",
            headers=make_headers(device_id),
            json={
                "lat": SHANGHAI_LAT,
                "lng": SHANGHAI_LNG,
                "emotion_filter": emotion,
                "radius_km": 5.0,
                "limit": 10,
            },
        )
        if emo_nearby.status_code == 200:
            emo_places = safe_json(emo_nearby).get("places", [])
            print(f"    emotion_filter={emotion} → {len(emo_places)} places")
        else:
            print(f"    emotion_filter={emotion} → status={emo_nearby.status_code}")

    # === SUMMARY ===
    client.close()
    total = passed + failed
    print(f"\n{'='*60}")
    print(f"Results: {passed}/{total} passed, {failed} failed")
    if errors:
        print(f"Failed: {', '.join(errors)}")
    print(f"{'='*60}")

    # Diagnosis
    print("\n[Diagnosis]")
    if not cards_with_place_id:
        print("  ! Discovery feed cards have NO place_id — clicking a card cannot navigate")
        print("    to a real nearby location. The card→place linkage is missing.")
        print("  ! Fix: feed_aggregator._get_space_curation() should query nearby places")
        print("    (or PlaceEmotion table) to attach place_id + coordinates to each card.")
    elif not cards_with_coords:
        print("  ! Cards have place_id but no coordinates — partial linkage.")
    else:
        print("  OK Cards have both place_id and coordinates.")

    if cards and places:
        if not matched_archetypes:
            print("  ! Card archetypes don't match any nearby place types.")
            print("    The space_type→place_type mapping may be broken.")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(run_test())
