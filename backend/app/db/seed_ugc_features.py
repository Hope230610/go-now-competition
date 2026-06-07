"""Seed script — UGC feature vectors for existing POIs.

Run with: python -m app.db.seed_ugc_features

Adds UGC-derived feature vectors (quiet/crowd/wait_risk/solo/date/recovery/noise)
to all seed places, enabling the Route Engine's 8D scoring system.
"""

import asyncio
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.discovery.place import Place
from app.models.route import UGCFeature


# Map: place_name -> UGC feature dict
# Each entry has 7 floats (0.0-1.0) and source="preset"
UGC_SEED_DATA: dict[str, dict] = {
    # ── quiet_cafe (5) ──────────────────────────────────────────────
    "街角咖啡店": {
        "quiet_score": 0.85, "crowd_score": 0.15, "wait_risk": 0.20,
        "solo_friendly": 0.90, "date_friendly": 0.60, "recovery_value": 0.75,
        "noise_level": 0.20,
    },
    "河畔咖啡": {
        "quiet_score": 0.80, "crowd_score": 0.20, "wait_risk": 0.25,
        "solo_friendly": 0.85, "date_friendly": 0.70, "recovery_value": 0.70,
        "noise_level": 0.25,
    },
    "独立书店": {
        "quiet_score": 0.90, "crowd_score": 0.10, "wait_risk": 0.10,
        "solo_friendly": 0.95, "date_friendly": 0.45, "recovery_value": 0.80,
        "noise_level": 0.15,
    },
    "城市书房": {
        "quiet_score": 0.95, "crowd_score": 0.10, "wait_risk": 0.05,
        "solo_friendly": 0.95, "date_friendly": 0.30, "recovery_value": 0.80,
        "noise_level": 0.10,
    },
    "浦东安静咖啡": {
        "quiet_score": 0.80, "crowd_score": 0.20, "wait_risk": 0.25,
        "solo_friendly": 0.85, "date_friendly": 0.55, "recovery_value": 0.70,
        "noise_level": 0.25,
    },

    # ── park_bench (5) ──────────────────────────────────────────────
    "社区公园长椅": {
        "quiet_score": 0.75, "crowd_score": 0.25, "wait_risk": 0.05,
        "solo_friendly": 0.85, "date_friendly": 0.50, "recovery_value": 0.70,
        "noise_level": 0.30,
    },
    "城市绿地": {
        "quiet_score": 0.70, "crowd_score": 0.30, "wait_risk": 0.05,
        "solo_friendly": 0.80, "date_friendly": 0.55, "recovery_value": 0.65,
        "noise_level": 0.35,
    },
    "植物园": {
        "quiet_score": 0.80, "crowd_score": 0.20, "wait_risk": 0.10,
        "solo_friendly": 0.85, "date_friendly": 0.70, "recovery_value": 0.85,
        "noise_level": 0.20,
    },
    "徐汇公园绿地": {
        "quiet_score": 0.75, "crowd_score": 0.25, "wait_risk": 0.05,
        "solo_friendly": 0.80, "date_friendly": 0.60, "recovery_value": 0.70,
        "noise_level": 0.25,
    },
    "长宁绿道长椅": {
        "quiet_score": 0.70, "crowd_score": 0.20, "wait_risk": 0.05,
        "solo_friendly": 0.85, "date_friendly": 0.50, "recovery_value": 0.65,
        "noise_level": 0.30,
    },

    # ── bookstore (3) ───────────────────────────────────────────────
    # "城市书房" already covered above
    # "独立书店" already covered above
    "静安图书馆": {
        "quiet_score": 0.90, "crowd_score": 0.15, "wait_risk": 0.10,
        "solo_friendly": 0.90, "date_friendly": 0.30, "recovery_value": 0.75,
        "noise_level": 0.10,
    },

    # ── river_walk (3) ──────────────────────────────────────────────
    "滨江步道": {
        "quiet_score": 0.60, "crowd_score": 0.40, "wait_risk": 0.05,
        "solo_friendly": 0.80, "date_friendly": 0.75, "recovery_value": 0.80,
        "noise_level": 0.35,
    },
    "苏州河滨河步道": {
        "quiet_score": 0.65, "crowd_score": 0.30, "wait_risk": 0.05,
        "solo_friendly": 0.80, "date_friendly": 0.70, "recovery_value": 0.75,
        "noise_level": 0.30,
    },
    "陆家嘴滨江": {
        "quiet_score": 0.50, "crowd_score": 0.50, "wait_risk": 0.10,
        "solo_friendly": 0.70, "date_friendly": 0.80, "recovery_value": 0.70,
        "noise_level": 0.40,
    },

    # ── viewpoint (3) ───────────────────────────────────────────────
    "外滩观景平台": {
        "quiet_score": 0.30, "crowd_score": 0.75, "wait_risk": 0.40,
        "solo_friendly": 0.60, "date_friendly": 0.85, "recovery_value": 0.60,
        "noise_level": 0.50,
    },
    "环球金融中心观光厅": {
        "quiet_score": 0.60, "crowd_score": 0.45, "wait_risk": 0.50,
        "solo_friendly": 0.65, "date_friendly": 0.80, "recovery_value": 0.55,
        "noise_level": 0.30,
    },
    "北外滩观景平台": {
        "quiet_score": 0.55, "crowd_score": 0.45, "wait_risk": 0.15,
        "solo_friendly": 0.70, "date_friendly": 0.80, "recovery_value": 0.65,
        "noise_level": 0.35,
    },

    # ── art_space (3) ───────────────────────────────────────────────
    "艺术展览馆": {
        "quiet_score": 0.75, "crowd_score": 0.25, "wait_risk": 0.20,
        "solo_friendly": 0.85, "date_friendly": 0.70, "recovery_value": 0.70,
        "noise_level": 0.20,
    },
    "西岸美术馆": {
        "quiet_score": 0.80, "crowd_score": 0.20, "wait_risk": 0.15,
        "solo_friendly": 0.85, "date_friendly": 0.75, "recovery_value": 0.75,
        "noise_level": 0.15,
    },
    "M50创意园区": {
        "quiet_score": 0.65, "crowd_score": 0.35, "wait_risk": 0.10,
        "solo_friendly": 0.80, "date_friendly": 0.65, "recovery_value": 0.60,
        "noise_level": 0.30,
    },

    # ── indie_shop (3) ──────────────────────────────────────────────
    "市集广场": {
        "quiet_score": 0.30, "crowd_score": 0.70, "wait_risk": 0.30,
        "solo_friendly": 0.55, "date_friendly": 0.75, "recovery_value": 0.50,
        "noise_level": 0.55,
    },
    "安福路独立小店": {
        "quiet_score": 0.50, "crowd_score": 0.45, "wait_risk": 0.15,
        "solo_friendly": 0.75, "date_friendly": 0.70, "recovery_value": 0.55,
        "noise_level": 0.40,
    },
    "愚园路创意街区": {
        "quiet_score": 0.55, "crowd_score": 0.40, "wait_risk": 0.10,
        "solo_friendly": 0.70, "date_friendly": 0.70, "recovery_value": 0.55,
        "noise_level": 0.35,
    },

    # ── market (4) ──────────────────────────────────────────────────
    "网红奶茶店": {
        "quiet_score": 0.15, "crowd_score": 0.80, "wait_risk": 0.65,
        "solo_friendly": 0.40, "date_friendly": 0.55, "recovery_value": 0.45,
        "noise_level": 0.60,
    },
    "深夜食堂": {
        "quiet_score": 0.45, "crowd_score": 0.50, "wait_risk": 0.35,
        "solo_friendly": 0.70, "date_friendly": 0.55, "recovery_value": 0.60,
        "noise_level": 0.45,
    },
    "昌里路夜市": {
        "quiet_score": 0.10, "crowd_score": 0.90, "wait_risk": 0.55,
        "solo_friendly": 0.40, "date_friendly": 0.60, "recovery_value": 0.40,
        "noise_level": 0.75,
    },
    "黄河路美食街": {
        "quiet_score": 0.15, "crowd_score": 0.85, "wait_risk": 0.50,
        "solo_friendly": 0.35, "date_friendly": 0.65, "recovery_value": 0.45,
        "noise_level": 0.70,
    },

    # ── nature_trail (3) ────────────────────────────────────────────
    "城市骑行道": {
        "quiet_score": 0.55, "crowd_score": 0.35, "wait_risk": 0.05,
        "solo_friendly": 0.80, "date_friendly": 0.70, "recovery_value": 0.80,
        "noise_level": 0.30,
    },
    "世纪公园绿道": {
        "quiet_score": 0.70, "crowd_score": 0.25, "wait_risk": 0.05,
        "solo_friendly": 0.85, "date_friendly": 0.65, "recovery_value": 0.85,
        "noise_level": 0.20,
    },
    "共青森林公园步道": {
        "quiet_score": 0.80, "crowd_score": 0.15, "wait_risk": 0.05,
        "solo_friendly": 0.85, "date_friendly": 0.60, "recovery_value": 0.90,
        "noise_level": 0.15,
    },

    # ── spa (2) ─────────────────────────────────────────────────────
    "静安SPA馆": {
        "quiet_score": 0.90, "crowd_score": 0.10, "wait_risk": 0.30,
        "solo_friendly": 0.80, "date_friendly": 0.65, "recovery_value": 0.90,
        "noise_level": 0.10,
    },
    "汤连得温泉": {
        "quiet_score": 0.75, "crowd_score": 0.35, "wait_risk": 0.40,
        "solo_friendly": 0.70, "date_friendly": 0.75, "recovery_value": 0.85,
        "noise_level": 0.30,
    },

    # ── community_space (3) ────────────────────────────────────────
    "社区活动中心": {
        "quiet_score": 0.55, "crowd_score": 0.45, "wait_risk": 0.10,
        "solo_friendly": 0.60, "date_friendly": 0.40, "recovery_value": 0.50,
        "noise_level": 0.40,
    },
    "徐汇共享办公空间": {
        "quiet_score": 0.70, "crowd_score": 0.30, "wait_risk": 0.15,
        "solo_friendly": 0.85, "date_friendly": 0.25, "recovery_value": 0.55,
        "noise_level": 0.30,
    },
    "浦东社区图书馆": {
        "quiet_score": 0.85, "crowd_score": 0.15, "wait_risk": 0.05,
        "solo_friendly": 0.90, "date_friendly": 0.30, "recovery_value": 0.70,
        "noise_level": 0.15,
    },

    # ── open_square (3) ────────────────────────────────────────────
    "南京路步行街": {
        "quiet_score": 0.10, "crowd_score": 0.90, "wait_risk": 0.30,
        "solo_friendly": 0.50, "date_friendly": 0.70, "recovery_value": 0.35,
        "noise_level": 0.70,
    },
    "人民广场": {
        "quiet_score": 0.25, "crowd_score": 0.75, "wait_risk": 0.15,
        "solo_friendly": 0.55, "date_friendly": 0.60, "recovery_value": 0.40,
        "noise_level": 0.60,
    },
    "新天地广场": {
        "quiet_score": 0.40, "crowd_score": 0.60, "wait_risk": 0.25,
        "solo_friendly": 0.60, "date_friendly": 0.80, "recovery_value": 0.50,
        "noise_level": 0.45,
    },

    # ── Additional POIs from seed_places.py (existing entries) ──────
    "购物中心中庭": {
        "quiet_score": 0.20, "crowd_score": 0.75, "wait_risk": 0.20,
        "solo_friendly": 0.55, "date_friendly": 0.65, "recovery_value": 0.40,
        "noise_level": 0.55,
    },
    "面包房": {
        "quiet_score": 0.50, "crowd_score": 0.40, "wait_risk": 0.30,
        "solo_friendly": 0.70, "date_friendly": 0.55, "recovery_value": 0.55,
        "noise_level": 0.40,
    },
    "甜品店": {
        "quiet_score": 0.45, "crowd_score": 0.45, "wait_risk": 0.35,
        "solo_friendly": 0.65, "date_friendly": 0.70, "recovery_value": 0.60,
        "noise_level": 0.40,
    },
    "老字号面馆": {
        "quiet_score": 0.35, "crowd_score": 0.55, "wait_risk": 0.40,
        "solo_friendly": 0.60, "date_friendly": 0.50, "recovery_value": 0.50,
        "noise_level": 0.50,
    },
    "河边跑道": {
        "quiet_score": 0.55, "crowd_score": 0.35, "wait_risk": 0.05,
        "solo_friendly": 0.85, "date_friendly": 0.60, "recovery_value": 0.80,
        "noise_level": 0.30,
    },
    "健身房": {
        "quiet_score": 0.20, "crowd_score": 0.60, "wait_risk": 0.30,
        "solo_friendly": 0.75, "date_friendly": 0.45, "recovery_value": 0.60,
        "noise_level": 0.55,
    },
    "游泳馆": {
        "quiet_score": 0.40, "crowd_score": 0.45, "wait_risk": 0.25,
        "solo_friendly": 0.80, "date_friendly": 0.50, "recovery_value": 0.70,
        "noise_level": 0.45,
    },
    "社区篮球场": {
        "quiet_score": 0.20, "crowd_score": 0.60, "wait_risk": 0.10,
        "solo_friendly": 0.50, "date_friendly": 0.40, "recovery_value": 0.55,
        "noise_level": 0.60,
    },
    "桌游吧": {
        "quiet_score": 0.20, "crowd_score": 0.65, "wait_risk": 0.30,
        "solo_friendly": 0.55, "date_friendly": 0.65, "recovery_value": 0.50,
        "noise_level": 0.60,
    },
}


async def seed_ugc_features(session: AsyncSession | None = None):
    """Seed UGC feature vectors for all matching POIs.

    Uses PostgreSQL upsert (ON CONFLICT DO UPDATE) so re-running
    is safe and idempotent.
    """
    close_session = False
    if session is None:
        session = AsyncSessionLocal()
        close_session = True

    try:
        async with session if not close_session else session as db:
            # Query all places and build name -> id lookup
            result = await db.execute(select(Place.id, Place.name))
            place_rows = result.all()
            name_to_id = {row.name: row.id for row in place_rows}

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
                await db.execute(stmt)
                inserted += 1

            await db.commit()
            print(f"UGC features: {inserted} upserted, {skipped} skipped (place not found).")
    finally:
        if close_session:
            await session.close()


if __name__ == "__main__":
    asyncio.run(seed_ugc_features())
