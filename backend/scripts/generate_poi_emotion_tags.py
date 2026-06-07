"""Batch POI emotion tag generator.

Scans all Place records without need_scores and generates
8-dimension emotion tags using LLM.

Usage:
    python -m scripts.generate_poi_emotion_tags [--dry-run] [--limit N] [--force]
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.discovery.place import Place
from app.services.poi_emotion_tagger import POIEmotionTagger


async def main():
    parser = argparse.ArgumentParser(description="Generate POI emotion tags")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    parser.add_argument("--limit", type=int, default=0, help="Max POIs to process (0=all)")
    parser.add_argument("--force", action="store_true", help="Overwrite existing need_scores")
    args = parser.parse_args()

    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    tagger = POIEmotionTagger()
    processed = 0
    failed = 0

    async with async_session() as session:
        # Query POIs that need tagging
        stmt = select(Place)
        if not args.force:
            stmt = stmt.where(or_(Place.need_scores.is_(None), Place.need_scores == {}))
        if args.limit:
            stmt = stmt.limit(args.limit)

        result = await session.execute(stmt)
        places = result.scalars().all()

        print(f"Found {len(places)} POIs to process")

        for place in places:
            tags = place.tags if isinstance(place.tags, list) else []
            emotion_tags = await tagger.tag_single(
                place_type=place.place_type or place.poi_category or "",
                tags=tags,
                rating=place.rating,
                price_level=place.price_level,
                atmosphere_summary=place.atmosphere_summary,
            )

            if emotion_tags:
                if args.dry_run:
                    print(f"  [DRY] {place.name}: {emotion_tags}")
                else:
                    place.need_scores = emotion_tags
                    processed += 1
                    print(f"  [OK] {place.name}: {emotion_tags}")
            else:
                failed += 1
                print(f"  [FAIL] {place.name}")

        if not args.dry_run and processed > 0:
            await session.commit()
            print(f"\nCommitted {processed} POI updates")

    print(f"\nDone: {processed} processed, {failed} failed")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
