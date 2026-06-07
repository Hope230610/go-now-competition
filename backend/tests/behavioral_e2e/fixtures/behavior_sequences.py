"""Synthetic behavior event sequence fixtures.

Generates realistic BehaviorEvent-like dictionaries for testing
the behavioral pipeline without real user data.
"""

import random
from datetime import datetime, timedelta


EVENT_TYPES = ["visit", "save", "unsave", "click_through", "dwell", "dismiss"]

ARCHETYPES = [
    "quiet_cafe", "bookstore", "park", "nature_walk",
    "library", "sports", "nightlife", "cafe", "adventure",
]

EMOTION_STATES = ["sadness", "anxiety", "fatigue", "boredom", "happiness", "stress", "loneliness"]


def create_behavior_sequence(
    n: int = 10,
    user_id: int = 1,
    session_id: int = 1,
    start_time: datetime | None = None,
    event_type_distribution: dict[str, float] | None = None,
    seed: int | None = None,
) -> list[dict]:
    """Create a sequence of n synthetic behavior events.

    Args:
        n: Number of events to generate.
        user_id: User ID to attach to events.
        session_id: Session ID to attach to events.
        start_time: Starting timestamp (defaults to now).
        event_type_distribution: Probability weights per event type.
        seed: Random seed for reproducibility.

    Returns:
        List of dicts mimicking UserBehaviorEvent columns.
    """
    rng = random.Random(seed)
    if start_time is None:
        start_time = datetime.utcnow()

    if event_type_distribution is None:
        event_type_distribution = {
            "visit": 0.3,
            "save": 0.2,
            "click_through": 0.2,
            "dwell": 0.15,
            "dismiss": 0.1,
            "unsave": 0.05,
        }

    types = list(event_type_distribution.keys())
    weights = [event_type_distribution[t] for t in types]

    events = []
    current_time = start_time

    for i in range(n):
        event_type = rng.choices(types, weights=weights, k=1)[0]
        current_time += timedelta(minutes=rng.randint(5, 60))

        event = {
            "user_id": user_id,
            "session_id": session_id,
            "event_type": event_type,
            "place_id": rng.randint(1, 20),
            "device_id": "00000000-0000-0000-0000-000000000001",
            "event_data": {
                "archetype": rng.choice(ARCHETYPES),
                "emotion_at_time": rng.choice(EMOTION_STATES),
                "dwell_seconds": rng.randint(10, 300) if event_type == "dwell" else None,
                "sequence_index": i,
            },
            "created_at": current_time,
        }
        events.append(event)

    return events


def create_activation_sequence(
    user_id: int = 1,
    session_id: int = 1,
) -> list[dict]:
    """Create a sequence simulating a complete activation flow (L0→L3).

    Events: visit → dwell → click_through → save (activation path).
    """
    start = datetime.utcnow()
    return [
        {
            "user_id": user_id,
            "session_id": session_id,
            "event_type": "visit",
            "place_id": 1,
            "device_id": "00000000-0000-0000-0000-000000000001",
            "event_data": {"archetype": "quiet_cafe", "phase": "discovery"},
            "created_at": start,
        },
        {
            "user_id": user_id,
            "session_id": session_id,
            "event_type": "dwell",
            "place_id": 1,
            "device_id": "00000000-0000-0000-0000-000000000001",
            "event_data": {"archetype": "quiet_cafe", "dwell_seconds": 45, "phase": "consideration"},
            "created_at": start + timedelta(seconds=45),
        },
        {
            "user_id": user_id,
            "session_id": session_id,
            "event_type": "click_through",
            "place_id": 1,
            "device_id": "00000000-0000-0000-0000-000000000001",
            "event_data": {"archetype": "quiet_cafe", "phase": "action_intent"},
            "created_at": start + timedelta(minutes=2),
        },
        {
            "user_id": user_id,
            "session_id": session_id,
            "event_type": "save",
            "place_id": 1,
            "device_id": "00000000-0000-0000-0000-000000000001",
            "event_data": {"archetype": "quiet_cafe", "phase": "committed"},
            "created_at": start + timedelta(minutes=3),
        },
    ]


def create_loop_sequence(
    user_id: int = 1,
    session_id: int = 1,
    repeated_archetype: str = "quiet_cafe",
    count: int = 5,
) -> list[dict]:
    """Create a sequence simulating a recommendation loop (same archetype repeated)."""
    start = datetime.utcnow()
    events = []
    for i in range(count):
        events.append({
            "user_id": user_id,
            "session_id": session_id + i,
            "event_type": "visit",
            "place_id": 1,
            "device_id": "00000000-0000-0000-0000-000000000001",
            "event_data": {"archetype": repeated_archetype, "loop_index": i},
            "created_at": start + timedelta(days=i),
        })
    return events
