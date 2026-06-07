# -*- coding: utf-8 -*-
"""Batch need_scores computer — assigns need_scores to all places.

Usage: python -m app.scripts.batch_compute_needs
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.atmosphere import Atmosphere
from app.models.discovery.place import Place, PlaceEmotion

# Atmosphere group -> default need_scores contribution
GROUP_NEED_PROFILES: dict[str, dict[str, float]] = {
    "safety": {"recovery": 0.8, "exploration": 0.1, "connection": 0.2, "release": 0.1},
    "release": {"recovery": 0.3, "exploration": 0.3, "connection": 0.1, "release": 0.8},
    "exploration": {"recovery": 0.1, "exploration": 0.8, "connection": 0.3, "release": 0.2},
    "connection": {"recovery": 0.2, "exploration": 0.2, "connection": 0.8, "release": 0.1},
    "observation": {"recovery": 0.6, "exploration": 0.3, "connection": 0.1, "release": 0.2},
}

# Emotion label -> need contribution boost
EMOTION_NEED_BOOST: dict[str, dict[str, float]] = {
    "疲劳": {"recovery": 0.3},
    "压力": {"release": 0.3, "recovery": 0.2},
    "焦虑": {"recovery": 0.3, "release": 0.2},
    "无聊": {"exploration": 0.3},
    "孤独": {"connection": 0.3},
    "烦躁": {"release": 0.3},
    "低落": {"recovery": 0.2, "connection": 0.2},
}


async def batch_compute(session: AsyncSession) -> dict:
    """Compute need_scores for all places without them."""
    # Build atmosphere lookup
    atms = (await session.execute(select(Atmosphere))).scalars().all()
    atm_id_to_group = {a.atmosphere_id: a.group for a in atms}

    # Load all place emotions
    pe_stmt = select(PlaceEmotion)
    pe_rows = (await session.execute(pe_stmt)).scalars().all()
    place_emotions: dict[int, list[str]] = {}
    for pe in pe_rows:
        place_emotions.setdefault(pe.place_id, []).append(pe.emotion_label)

    # Process places
    stmt = select(Place).where(Place.need_scores.is_(None))
    places = (await session.execute(stmt)).scalars().all()

    computed = 0
    skipped = 0

    for place in places:
        needs = {"recovery": 0.0, "exploration": 0.0, "connection": 0.0, "release": 0.0}

        # Base from atmosphere group
        if place.atmosphere_id:
            group = atm_id_to_group.get(place.atmosphere_id)
            if group and group in GROUP_NEED_PROFILES:
                for k, v in GROUP_NEED_PROFILES[group].items():
                    needs[k] += v

        # Boost from emotion labels
        emotions = place_emotions.get(place.id, [])
        for emotion in emotions:
            if emotion in EMOTION_NEED_BOOST:
                for k, v in EMOTION_NEED_BOOST[emotion].items():
                    needs[k] += v

        # Normalize
        total = sum(needs.values())
        if total > 0:
            place.need_scores = {k: round(v / total, 4) for k, v in needs.items()}
            computed += 1
        else:
            skipped += 1

    await session.flush()

    return {
        "total_places": len(places),
        "computed": computed,
        "skipped": skipped,
    }


async def main():
    from app.db.session import async_session_factory

    async with async_session_factory() as session:
        stats = await batch_compute(session)
        await session.commit()
        print(f"Batch need_scores computation complete:")
        print(f"  Total places: {stats['total_places']}")
        print(f"  Computed: {stats['computed']}")
        print(f"  Skipped: {stats['skipped']}")


if __name__ == "__main__":
    asyncio.run(main())
