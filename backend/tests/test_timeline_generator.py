"""Tests for RouteTimelineGenerator."""

from datetime import datetime

from app.schemas.route import RouteLeg, RouteStop
from app.services.route_planner.timeline_generator import (
    RouteTimelineGenerator,
    TimelineEntry,
)


def _make_stop(name, stop_type, arrival_min, dwell_min):
    return RouteStop(
        place_id=1,
        place_name=name,
        stop_type=stop_type,
        scene_id=stop_type,
        latitude=39.9,
        longitude=116.4,
        estimated_arrival_minutes=arrival_min,
        estimated_dwell_minutes=dwell_min,
        stop_reason="test",
    )


def _make_leg(from_id, to_id, dist_m, walk_min):
    return RouteLeg(
        from_place_id=from_id,
        to_place_id=to_id,
        distance_meters=dist_m,
        estimated_walk_minutes=walk_min,
    )


class TestTimelineGeneration:
    """Test timeline generation from route stops."""

    def test_basic_timeline(self):
        departure = datetime(2026, 6, 6, 17, 0)
        stops = [
            _make_stop("咖啡馆", "rest", 0, 45),
            _make_stop("公园", "walk", 45, 30),
            _make_stop("书店", "enjoy", 75, 30),
        ]
        legs = [
            _make_leg(1, 2, 800, 10),
            _make_leg(2, 3, 500, 6),
        ]

        timeline = RouteTimelineGenerator.generate(departure, stops, legs)

        assert len(timeline) == 3

        # First stop: arrives at departure time
        assert timeline[0]["arrival_time"] == "17:00"
        assert timeline[0]["leave_time"] == "17:45"
        assert timeline[0]["travel_from_previous"] is None

        # Second stop: arrival already includes walk time in the offset
        assert timeline[1]["arrival_time"] == "17:45"
        assert timeline[1]["leave_time"] == "18:15"
        assert timeline[1]["travel_from_previous"] == "步行 10 分钟"
        assert timeline[1]["distance_from_previous"] == "800m"

        # Third stop
        assert timeline[2]["arrival_time"] == "18:15"
        assert timeline[2]["travel_from_previous"] == "步行 6 分钟"
        assert timeline[2]["distance_from_previous"] == "500m"

    def test_empty_stops(self):
        departure = datetime(2026, 6, 6, 17, 0)
        timeline = RouteTimelineGenerator.generate(departure, [], [])
        assert timeline == []

    def test_single_stop(self):
        departure = datetime(2026, 6, 6, 17, 0)
        stops = [_make_stop("咖啡馆", "rest", 0, 45)]
        timeline = RouteTimelineGenerator.generate(departure, stops, [])
        assert len(timeline) == 1
        assert timeline[0]["arrival_time"] == "17:00"
        assert timeline[0]["leave_time"] == "17:45"
        assert timeline[0]["travel_from_previous"] is None

    def test_long_walk_format(self):
        departure = datetime(2026, 6, 6, 17, 0)
        stops = [
            _make_stop("A", "rest", 0, 30),
            _make_stop("B", "walk", 30, 30),
        ]
        legs = [_make_leg(1, 2, 5000, 65)]

        timeline = RouteTimelineGenerator.generate(departure, stops, legs)
        assert timeline[1]["travel_from_previous"] == "步行 1小时5分钟"

    def test_distance_km_format(self):
        departure = datetime(2026, 6, 6, 17, 0)
        stops = [
            _make_stop("A", "rest", 0, 30),
            _make_stop("B", "walk", 30, 30),
        ]
        legs = [_make_leg(1, 2, 1500, 20)]

        timeline = RouteTimelineGenerator.generate(departure, stops, legs)
        assert timeline[1]["distance_from_previous"] == "1.5km"


class TestTimelineEntry:
    """Test TimelineEntry model."""

    def test_basic_entry(self):
        entry = TimelineEntry(
            place_name="咖啡馆",
            stop_type="rest",
            arrival_time="17:00",
            leave_time="17:45",
            dwell_minutes=45,
        )
        assert entry.closing_soon is False
        assert entry.travel_from_previous is None

    def test_with_travel_info(self):
        entry = TimelineEntry(
            place_name="公园",
            stop_type="walk",
            arrival_time="17:55",
            leave_time="18:25",
            dwell_minutes=30,
            travel_from_previous="步行 10 分钟",
            distance_from_previous="800m",
            closing_soon=True,
        )
        assert entry.closing_soon is True
        assert entry.travel_from_previous == "步行 10 分钟"
