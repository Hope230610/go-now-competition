"""Demo script for the Route Planner — exercises plan, adjust, and replan endpoints.

Usage:
    python scripts/demo_route_planner.py
    python scripts/demo_route_planner.py --emotion fatigue --text "想出去走走"
    python scripts/demo_route_planner.py --base-url http://localhost:8000
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import os

# Ensure backend app is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


async def run_demo(base_url: str, emotion: str, user_text: str) -> None:
    """Run the full route planning demo pipeline."""
    try:
        import httpx
    except ImportError:
        print("ERROR: httpx not installed. Run: pip install httpx")
        sys.exit(1)

    api = f"{base_url}/api/v1"
    headers = {"X-Device-ID": "demo-script-device", "Content-Type": "application/json"}

    print("=" * 60)
    print("  Go Now Route Planner — Demo")
    print("=" * 60)
    print(f"\n  Emotion: {emotion}")
    print(f"  Input:   {user_text}")
    print()

    async with httpx.AsyncClient(timeout=30.0) as client:
        # ── Step 1: Plan routes ──
        print("── Step 1: Planning routes ──")
        plan_payload = {
            "emotion": emotion,
            "user_lat": 31.2304,
            "user_lng": 121.4737,
            "time_budget_minutes": 180,
            "user_text": user_text,
        }

        resp = await client.post(f"{api}/routes/plan", json=plan_payload, headers=headers)
        resp.raise_for_status()
        plan_data = resp.json()

        routes = plan_data.get("routes", [])
        print(f"  Generated {len(routes)} route(s)")
        print(f"  Recovery goal: {plan_data.get('recovery_goal_label', plan_data.get('recovery_goal', 'N/A'))}")
        print(f"  Generation time: {plan_data.get('generation_time_ms', '?')}ms")
        print()

        for i, route in enumerate(routes):
            _print_route(route, i + 1)

        if not routes:
            print("  No routes generated. Check backend logs.")
            return

        # ── Step 2: Adjust route ──
        print("\n── Step 2: Adjusting route (less_walking) ──")
        first_route_id = routes[0]["route_id"]
        adjust_payload = {
            "route_id": first_route_id,
            "adjustment_type": "less_walking",
        }

        resp = await client.post(f"{api}/routes/adjust", json=adjust_payload, headers=headers)
        resp.raise_for_status()
        adjust_data = resp.json()

        adjusted_routes = adjust_data.get("routes", [])
        print(f"  Adjustment applied: {adjust_data.get('adjustment_applied', '?')}")
        print(f"  Adjusted routes: {len(adjusted_routes)}")

        if adjusted_routes:
            _print_route(adjusted_routes[0], 1, prefix="  Adjusted")

        # ── Step 3: Replan route ──
        print("\n── Step 3: Replanning route (after completing 1st stop) ──")
        first_stop = routes[0]["stops"][0] if routes[0].get("stops") else None
        completed_ids = [str(first_stop["place_id"])] if first_stop else []

        replan_payload = {
            "original_route_id": first_route_id,
            "completed_poi_ids": completed_ids,
            "replan_reason": "demo_partial_completion",
            "user_lat": 31.2304,
            "user_lng": 121.4737,
        }

        resp = await client.post(f"{api}/routes/replan", json=replan_payload, headers=headers)
        resp.raise_for_status()
        replan_data = resp.json()

        print(f"  Replan status: {replan_data.get('replan_status', '?')}")
        print(f"  Completed stops: {replan_data.get('completed_stops_count', '?')}")
        print(f"  New stops: {replan_data.get('new_stops_count', '?')}")
        print(f"  Remaining time: {replan_data.get('remaining_time_minutes', '?')}min")

        replanned_route = replan_data.get("route")
        if replanned_route:
            _print_route(replanned_route, 1, prefix="  Replanned")

        # ── Step 4: Submit feedback ──
        print("\n── Step 4: Submitting feedback (like) ──")
        feedback_payload = {"feedback_action": "like", "stops_visited": len(routes[0].get("stops", []))}
        resp = await client.post(
            f"{api}/routes/{first_route_id}/feedback",
            json=feedback_payload,
            headers=headers,
        )
        if resp.status_code < 400:
            print("  Feedback submitted successfully")
        else:
            print(f"  Feedback returned {resp.status_code} (non-critical)")

    print("\n" + "=" * 60)
    print("  Demo complete!")
    print("=" * 60)

    # Dump full JSON
    dump_path = os.path.join(os.path.dirname(__file__), "..", "demo_output.json")
    with open(dump_path, "w", encoding="utf-8") as f:
        json.dump(plan_data, f, ensure_ascii=False, indent=2)
    print(f"\n  Full plan JSON saved to: {os.path.abspath(dump_path)}")


def _print_route(route: dict, index: int, prefix: str = "") -> None:
    """Pretty-print a single route."""
    label = prefix or f"Route {index}"
    score = route.get("route_score", {})
    final_score = score.get("final_score", 0)
    pct = int(final_score * 100) if final_score <= 1 else int(final_score)

    print(f"\n  {label}: {route.get('title', 'Untitled')} (score: {pct}%)")
    print(f"    Time: {route.get('estimated_total_minutes', '?')}min | "
          f"Distance: {route.get('total_distance_meters', '?')}m")

    stops = route.get("stops", [])
    for j, stop in enumerate(stops):
        eta = stop.get("estimated_arrival_minutes", "?")
        dwell = stop.get("estimated_dwell_minutes", "?")
        print(f"    [{j + 1}] {stop.get('place_name', '?')} "
              f"({stop.get('stop_type', '?')}) "
              f"— ETA {eta}min, stay {dwell}min")


def main():
    parser = argparse.ArgumentParser(description="Go Now Route Planner Demo")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Backend base URL")
    parser.add_argument("--emotion", default="fatigue", help="Emotion tag (fatigue, stress, anxiety, boredom, sadness)")
    parser.add_argument("--text", default="今天有点累，想出去走走放松一下", help="User input text")
    args = parser.parse_args()

    asyncio.run(run_demo(args.base_url, args.emotion, args.text))


if __name__ == "__main__":
    main()
