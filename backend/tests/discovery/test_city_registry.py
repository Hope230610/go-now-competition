"""Tests for CityRegistry — lookup, nearest, error handling."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.city_registry import CityRegistry, CityNotFoundError


def _make_city(id: int, name: str, lat: float, lng: float, active: bool = True):
    city = MagicMock()
    city.id = id
    city.name = name
    city.name_en = name
    city.center_lat = lat
    city.center_lng = lng
    city.is_active = active
    return city


@pytest.fixture
def registry():
    cities = [
        _make_city(1, "上海", 31.23, 121.47),
        _make_city(2, "北京", 39.90, 116.40),
        _make_city(3, "深圳", 22.54, 114.06),
    ]
    return CityRegistry(cities)


class TestCityRegistry:
    def test_get_by_name(self, registry):
        city = registry.get_by_name("上海")
        assert city.id == 1
        assert city.center_lat == 31.23

    def test_get_by_name_not_found(self, registry):
        with pytest.raises(CityNotFoundError):
            registry.get_by_name("拉萨")

    def test_get_by_id(self, registry):
        city = registry.get_by_id(2)
        assert city.name == "北京"

    def test_get_by_id_not_found(self, registry):
        with pytest.raises(CityNotFoundError):
            registry.get_by_id(999)

    def test_get_nearest_to_shanghai(self, registry):
        city = registry.get_nearest(lat=31.25, lng=121.50)
        assert city.name == "上海"

    def test_get_nearest_to_beijing(self, registry):
        city = registry.get_nearest(lat=39.95, lng=116.35)
        assert city.name == "北京"

    def test_get_nearest_to_shenzhen(self, registry):
        city = registry.get_nearest(lat=22.50, lng=114.10)
        assert city.name == "深圳"

    def test_all_active(self, registry):
        assert len(registry.all_active) == 3

    def test_inactive_city_excluded(self):
        cities = [
            _make_city(1, "上海", 31.23, 121.47, active=True),
            _make_city(2, "北京", 39.90, 116.40, active=False),
        ]
        registry = CityRegistry(cities)
        assert len(registry.all_active) == 1
        # Nearest to Beijing should be Shanghai since Beijing is inactive
        city = registry.get_nearest(lat=39.90, lng=116.40)
        assert city.name == "上海"
