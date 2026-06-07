"""RouteTimelineGenerator — converts minute offsets to real-world timestamps.

Transforms RouteStop.estimated_arrival_minutes into executable timeline
entries with actual arrival/leave times, walking info, and closing warnings.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import structlog
from pydantic import BaseModel, Field

from app.schemas.route import RouteLeg, RouteStop

logger = structlog.get_logger(__name__)


class TimelineEntry(BaseModel):
    """A single stop in the executable timeline."""

    place_name: str
    stop_type: str
    arrival_time: str = Field(description="Arrival time HH:MM")
    leave_time: str = Field(description="Leave time HH:MM")
    dwell_minutes: int
    travel_from_previous: str | None = Field(
        default=None,
        description="Walking info from previous stop",
    )
    distance_from_previous: str | None = Field(
        default=None,
        description="Distance from previous stop",
    )
    closing_soon: bool = Field(
        default=False,
        description="True if place closes within 30 min of arrival",
    )


class RouteTimelineGenerator:
    """Generate executable timelines from route stops."""

    @staticmethod
    def generate(
        departure_time: datetime,
        stops: list[RouteStop],
        legs: list[RouteLeg],
    ) -> list[dict]:
        """Generate a timeline with real arrival/leave times.

        Args:
            departure_time: When the user plans to depart.
            stops: Route stops with estimated_arrival_minutes and dwell.
            legs: Route legs with walk minutes and distance.

        Returns:
            List of TimelineEntry dicts for the response.
        """
        if not stops:
            return []

        timeline: list[TimelineEntry] = []
        has_origin_leg = len(legs) == len(stops) and bool(legs) and legs[0].from_place_id == 0

        for i, stop in enumerate(stops):
            # Calculate travel info from previous stop
            travel_info = None
            distance_info = None

            leg_index = i if has_origin_leg else i - 1
            if leg_index >= 0 and leg_index < len(legs):
                leg = legs[leg_index]
                walk_min = leg.estimated_walk_minutes
                dist_m = leg.distance_meters

                if walk_min > 0:
                    if walk_min >= 60:
                        h = walk_min // 60
                        m = walk_min % 60
                        travel_info = f"步行 {h}小时{m}分钟" if m else f"步行 {h}小时"
                    else:
                        travel_info = f"步行 {walk_min} 分钟"

                if dist_m > 0:
                    if dist_m >= 1000:
                        distance_info = f"{dist_m / 1000:.1f}km"
                    else:
                        distance_info = f"{dist_m}m"

            # Calculate real times from departure_time + minute offset
            arrival_dt = departure_time + timedelta(
                minutes=stop.estimated_arrival_minutes
            )
            leave_dt = arrival_dt + timedelta(
                minutes=stop.estimated_dwell_minutes
            )

            timeline.append(
                TimelineEntry(
                    place_name=stop.place_name,
                    stop_type=stop.stop_type,
                    arrival_time=arrival_dt.strftime("%H:%M"),
                    leave_time=leave_dt.strftime("%H:%M"),
                    dwell_minutes=stop.estimated_dwell_minutes,
                    travel_from_previous=travel_info,
                    distance_from_previous=distance_info,
                    closing_soon=False,  # Will be set by constraint solver
                )
            )

        total_minutes = timeline[-1].leave_time if timeline else "00:00"
        logger.info(
            "timeline.generated",
            stop_count=len(timeline),
            departure=departure_time.strftime("%H:%M"),
            entries=[(e.arrival_time, e.place_name) for e in timeline],
        )

        return [e.model_dump() for e in timeline]
