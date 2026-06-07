"""Unified seed runner — executes all seed scripts in dependency order.

Run with: python -m app.db.seed_all

Seeds in order:
  1. Scenes (scene archetypes)
  2. Places (real-world locations with emotion associations)
  3. Place-Scene associations
  4. Emotion-Scene mapping rules
  5. UGC feature vectors
"""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal


async def seed_scenes(session: AsyncSession):
    """Insert default scene archetypes if not already present."""
    from app.db.seed_scenes import DEFAULT_SCENES
    from app.models.discovery.scene import Scene

    result = await session.execute(select(Scene).limit(1))
    if result.scalar_one_or_none():
        print("  Scenes already seeded, skipping.")
        return 0

    count = 0
    for scene_data in DEFAULT_SCENES:
        stmt = (
            pg_insert(Scene)
            .values(**scene_data)
            .on_conflict_do_nothing(constraint="uq_scenes_scene_id")
        )
        await session.execute(stmt)
        count += 1

    await session.commit()
    print(f"  Seeded {count} scenes.")
    return count


async def seed_places_data(session: AsyncSession):
    """Insert places and their emotion associations.

    Follows the same pattern as app.db.seed_places but accepts an
    external session so it can be composed with other seed steps.
    """
    from app.db.seed_places import SEED_DATA
    from app.models.discovery.place import Place, PlaceEmotion

    result = await session.execute(select(Place).limit(1))
    if result.scalar_one_or_none():
        print("  Places already seeded, skipping.")
        return 0

    count = 0
    for place_data in SEED_DATA:
        # Make a copy so we don't mutate the module-level list
        data = dict(place_data)
        emotions = data.pop("emotions")
        place = Place(**data)
        session.add(place)
        await session.flush()

        for emotion_data in emotions:
            pe = PlaceEmotion(place_id=place.id, **emotion_data)
            session.add(pe)
        count += 1

    await session.commit()
    print(f"  Seeded {count} places with emotion associations.")
    return count


async def seed_place_scenes_data(session: AsyncSession):
    """Insert place-to-scene associations."""
    from app.db.seed_place_scenes import PLACE_SCENE_SEEDS
    from app.models.discovery.place import Place
    from app.models.discovery.place_scene import PlaceScene

    # Check if place_scenes already has seed data
    result = await session.execute(
        select(PlaceScene).where(PlaceScene.source == "seed").limit(1)
    )
    if result.scalar_one_or_none():
        print("  Place-scenes already seeded, skipping.")
        return 0

    # Build name -> id lookup
    place_result = await session.execute(select(Place.id, Place.name))
    name_to_id = {row.name: row.id for row in place_result.all()}

    count = 0
    skipped = 0
    for place_name, scene_id, affinity, source in PLACE_SCENE_SEEDS:
        place_id = name_to_id.get(place_name)
        if place_id is None:
            skipped += 1
            continue

        stmt = (
            pg_insert(PlaceScene)
            .values(
                place_id=place_id,
                scene_id=scene_id,
                affinity=affinity,
                source=source,
            )
            .on_conflict_do_nothing(constraint="uq_place_scenes_pair")
        )
        await session.execute(stmt)
        count += 1

    await session.commit()
    print(f"  Seeded {count} place-scene associations, {skipped} skipped (place not found).")
    return count


async def seed_emotion_scene_rules_data(session: AsyncSession):
    """Insert emotion-to-scene mapping rules."""
    from app.db.seed_emotion_scene_rules import DEFAULT_EMOTION_SCENE_RULES

    # Check if rules already exist
    try:
        from app.models.discovery.scene import EmotionSceneRule
        result = await session.execute(select(EmotionSceneRule).limit(1))
        if result.scalar_one_or_none():
            print("  Emotion-scene rules already seeded, skipping.")
            return 0
    except Exception:
        # Model may not exist yet; try to find the right import
        print("  EmotionSceneRule model not found, skipping rule seeding.")
        return 0

    count = 0
    for rule_data in DEFAULT_EMOTION_SCENE_RULES:
        stmt = (
            pg_insert(EmotionSceneRule)
            .values(**rule_data)
            .on_conflict_do_nothing()
        )
        await session.execute(stmt)
        count += 1

    await session.commit()
    print(f"  Seeded {count} emotion-scene rules.")
    return count


async def seed_ugc_features_data(session: AsyncSession):
    """Insert UGC feature vectors for all matching POIs."""
    from app.db.seed_ugc_features import UGC_SEED_DATA
    from app.models.discovery.place import Place
    from app.models.route import UGCFeature

    # Build name -> id lookup
    result = await session.execute(select(Place.id, Place.name))
    name_to_id = {row.name: row.id for row in result.all()}

    inserted = 0
    skipped = 0
    for place_name, ugc_data in UGC_SEED_DATA.items():
        place_id = name_to_id.get(place_name)
        if place_id is None:
            skipped += 1
            continue

        stmt = (
            pg_insert(UGCFeature)
            .values(
                poi_id=str(place_id),
                quiet_score=ugc_data["quiet_score"],
                crowd_score=ugc_data["crowd_score"],
                wait_risk=ugc_data["wait_risk"],
                solo_friendly=ugc_data["solo_friendly"],
                date_friendly=ugc_data["date_friendly"],
                recovery_value=ugc_data["recovery_value"],
                noise_level=ugc_data["noise_level"],
                source="preset",
            )
            .on_conflict_do_update(
                constraint="uq_ugc_features_poi_id",
                set_={
                    "quiet_score": ugc_data["quiet_score"],
                    "crowd_score": ugc_data["crowd_score"],
                    "wait_risk": ugc_data["wait_risk"],
                    "solo_friendly": ugc_data["solo_friendly"],
                    "date_friendly": ugc_data["date_friendly"],
                    "recovery_value": ugc_data["recovery_value"],
                    "noise_level": ugc_data["noise_level"],
                    "source": "preset",
                },
            )
        )
        await session.execute(stmt)
        inserted += 1

    await session.commit()
    print(f"  UGC features: {inserted} upserted, {skipped} skipped (place not found).")
    return inserted


async def seed_emotion_profiles_data(session: AsyncSession):
    """Insert rule-based emotion profiles for all POIs."""
    from scripts.seed_emotion_profiles import seed_rule_based_profiles

    result = await seed_rule_based_profiles(session)
    return result["upserted"]


async def run_all_seeds():
    """Execute all seed scripts in dependency order."""
    print("=" * 60)
    print("Go Now — Unified Seed Runner")
    print("=" * 60)

    async with AsyncSessionLocal() as session:
        steps = [
            ("1/6 Scenes", seed_scenes),
            ("2/6 Places", seed_places_data),
            ("3/6 Place-Scenes", seed_place_scenes_data),
            ("4/6 Emotion-Scene Rules", seed_emotion_scene_rules_data),
            ("5/6 UGC Features", seed_ugc_features_data),
            ("6/6 Emotion Profiles", seed_emotion_profiles_data),
        ]

        for label, seed_func in steps:
            print(f"\n[{label}]")
            try:
                await seed_func(session)
            except Exception as e:
                print(f"  ERROR: {e}")
                print(f"  Skipping {label} (continuing with next step)...")

    print("\n" + "=" * 60)
    print("Seed complete.")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_all_seeds())
