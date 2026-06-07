# -*- coding: utf-8 -*-
"""Batch atmosphere classifier — assigns atmosphere_id to all places without one.

Usage: python -m app.scripts.batch_classify_atmospheres
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.place import Place
from app.services.atmosphere_classifier import AtmosphereClassifier


async def batch_classify(session: AsyncSession) -> dict:
    """Classify all places without atmosphere_id. Returns stats."""
    stmt = select(Place).where(Place.atmosphere_id.is_(None))
    places = (await session.execute(stmt)).scalars().all()

    classified = 0
    skipped = 0

    for place in places:
        atm_id, confidence = AtmosphereClassifier.classify(
            place.poi_category,
            None,  # contextual_attrs would come from PlaceEmotion
        )
        if atm_id and confidence >= 0.5:
            place.atmosphere_id = atm_id
            classified += 1
        else:
            skipped += 1

    await session.flush()

    total = len(places)
    coverage = (classified / total * 100) if total > 0 else 100.0

    stats = {
        "total_places": total,
        "classified": classified,
        "skipped": skipped,
        "coverage_pct": round(coverage, 1),
    }
    return stats


async def main():
    from app.db.session import async_session_factory

    async with async_session_factory() as session:
        stats = await batch_classify(session)
        await session.commit()
        print(f"Batch atmosphere classification complete:")
        print(f"  Total places: {stats['total_places']}")
        print(f"  Classified: {stats['classified']}")
        print(f"  Skipped: {stats['skipped']}")
        print(f"  Coverage: {stats['coverage_pct']}%")


if __name__ == "__main__":
    asyncio.run(main())
