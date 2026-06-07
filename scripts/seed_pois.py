"""POI seed script — batch-fetch and seed places from 高德 API.

Usage:
    cd backend
    python -m scripts.seed_pois --city Shanghai --dry-run
    python -m scripts.seed_pois --city Shanghai
    python -m scripts.seed_pois --city Beijing
    python -m scripts.seed_pois --all
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.core.city_registry import CityRegistry, set_city_registry
from app.db.session import AsyncSessionLocal
from app.models.discovery.city import City
from app.models.discovery.place import Place, PlaceEmotion
from app.repositories.place_repository import PlaceRepository
from app.services.emotion_tag_mapper import EmotionTagMapper
from app.services.poi_client import AmapClient

# Categories to seed per city
CATEGORIES = ["咖啡厅", "书店", "公园", "餐厅", "美术馆", "健身房", "花店", "电影院"]

# City center coordinates for POI search
CITY_CENTERS = {
    "Shanghai": {"name": "上海", "lat": 31.23, "lng": 121.47},
    "Beijing": {"name": "北京", "lat": 39.90, "lng": 116.40},
}


async def seed_city(
    city_key: str,
    dry_run: bool = False,
    max_per_category: int = 10,
) -> int:
    """Seed POIs for a single city. Returns count of seeded places."""
    center = CITY_CENTERS[city_key]
    client = AmapClient()
    mapper = EmotionTagMapper()

    async with AsyncSessionLocal() as db:
        # Load or create city
        registry = await CityRegistry.load(db)
        set_city_registry(registry)

        try:
            city = registry.get_by_name(center["name"])
        except Exception:
            print(f"City '{center['name']}' not found in DB. Run migration first.")
            return 0

        repo = PlaceRepository(db)
        total_seeded = 0

        for category in CATEGORIES:
            print(f"  Fetching: {category} in {center['name']}...")
            try:
                pois = await client.search_poi(
                    city=center["name"],
                    category=category,
                    lat=center["lat"],
                    lng=center["lng"],
                    radius=5000,
                    page_size=max_per_category,
                )
            except Exception as e:
                print(f"    Error fetching {category}: {e}")
                continue

            print(f"    Found {len(pois)} POIs")

            for poi in pois[:max_per_category]:
                # Map emotion tags
                emotions = mapper.map_category(category)

                if dry_run:
                    print(f"    [DRY RUN] {poi['name']} ({category}) -> {len(emotions)} emotions")
                    total_seeded += 1
                    continue

                # Upsert place
                place = await repo.upsert_from_poi(poi, city.id)
                total_seeded += 1

                # Add emotion tags
                for emo in emotions:
                    # Check if emotion already exists for this place
                    from sqlalchemy import select
                    existing = await db.execute(
                        select(PlaceEmotion).where(
                            PlaceEmotion.place_id == place.id,
                            PlaceEmotion.emotion_label == emo["label"],
                        )
                    )
                    if existing.scalar_one_or_none():
                        continue

                    pe = PlaceEmotion(
                        place_id=place.id,
                        emotion_label=emo["label"],
                        scenario_type=mapper.get_archetype_fit(category) or "general",
                        weight=emo["weight"],
                        reason=emo.get("reason", ""),
                    )
                    db.add(pe)

            await db.commit()
            print(f"    Seeded {len(pois[:max_per_category])} places for {category}")

        print(f"\nTotal seeded for {center['name']}: {total_seeded}")
        return total_seeded


async def main():
    parser = argparse.ArgumentParser(description="Seed POI data from 高德 API")
    parser.add_argument("--city", choices=["Shanghai", "Beijing"], help="City to seed")
    parser.add_argument("--all", action="store_true", help="Seed all cities")
    parser.add_argument("--dry-run", action="store_true", help="Don't write to DB")
    parser.add_argument("--max-per-category", type=int, default=10)
    args = parser.parse_args()

    if not args.city and not args.all:
        parser.print_help()
        return

    cities = list(CITY_CENTERS.keys()) if args.all else [args.city]

    for city_key in cities:
        print(f"\n=== Seeding {city_key} ===")
        count = await seed_city(
            city_key,
            dry_run=args.dry_run,
            max_per_category=args.max_per_category,
        )
        print(f"Done: {count} places")


if __name__ == "__main__":
    asyncio.run(main())
