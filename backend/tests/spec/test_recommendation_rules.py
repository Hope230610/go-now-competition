"""Recommendation rule enforcement tests.

Verify that recommendation constraints from the Spec are enforced:
count limits, field requirements, distinct types, safety rules, etc.
"""

from __future__ import annotations

import pytest

from app.spec.core.registry import SpecRegistry
from app.spec.enforcement.validators import RecommendationValidator
from app.spec.compiler.schema_compiler import (
    RecommendationItemOutput,
    RecommendationOutput,
)


class TestRecommendationConstraints:
    """Recommendation count and structure constraints from Spec."""

    def test_max_items_enforced_by_schema(
        self, registry: SpecRegistry, recommendation_validator: RecommendationValidator
    ):
        """Pydantic schema rejects more than max_items (3) items."""
        items = [
            RecommendationItemOutput(
                title=f"Item {i}",
                description="desc",
                reason="reason",
                location_name="loc",
                activity_type="咖啡",
                estimated_time="1小时",
                motivation_message="go",
            )
            for i in range(5)
        ]
        with pytest.raises(Exception):
            RecommendationOutput(items=items)

    def test_min_items_enforced_by_schema(
        self, registry: SpecRegistry, recommendation_validator: RecommendationValidator
    ):
        """Pydantic schema rejects empty items list (min_length=1)."""
        with pytest.raises(Exception):
            RecommendationOutput(items=[])

    def test_distinct_activity_types(
        self, registry: SpecRegistry, recommendation_validator: RecommendationValidator
    ):
        """Each recommendation must have a distinct activity_type."""
        items = [
            RecommendationItemOutput(
                title="Item 1",
                description="desc",
                reason="reason",
                location_name="loc",
                activity_type="咖啡",
                estimated_time="1小时",
                motivation_message="go",
            ),
            RecommendationItemOutput(
                title="Item 2",
                description="desc",
                reason="reason",
                location_name="loc",
                activity_type="咖啡",  # Duplicate!
                estimated_time="1小时",
                motivation_message="go",
            ),
        ]
        output = RecommendationOutput(items=items)
        result = recommendation_validator.validate(output)
        assert len(result.output.items) == 1  # Duplicate removed

    def test_field_length_limits_enforced_by_schema(
        self, registry: SpecRegistry, recommendation_validator: RecommendationValidator
    ):
        """Pydantic schema enforces field max lengths from Spec."""
        c = registry.get_recommendation_constraints()
        with pytest.raises(Exception):
            RecommendationItemOutput(
                title="x" * (c.title_max_length + 10),
                description="x" * (c.description_max_length + 10),
                reason="x" * (c.reason_max_length + 10),
                location_name="loc",
                activity_type="咖啡",
                estimated_time="1小时",
                motivation_message="x" * (c.motivation_max_length + 10),
            )

    def test_valid_activity_types_accepted(
        self, registry: SpecRegistry, recommendation_validator: RecommendationValidator
    ):
        """Valid activity types from Spec should pass."""
        valid_types = registry.get_activity_types()
        for atype in valid_types[:3]:
            item = RecommendationItemOutput(
                title="Test",
                description="desc",
                reason="reason",
                location_name="loc",
                activity_type=atype,
                estimated_time="1小时",
                motivation_message="go",
            )
            output = RecommendationOutput(items=[item])
            result = recommendation_validator.validate(output)
            assert result.passed, f"Activity type '{atype}' should be valid"

    def test_time_format_enforced(
        self, registry: SpecRegistry, recommendation_validator: RecommendationValidator
    ):
        """estimated_time must match realistic pattern."""
        item = RecommendationItemOutput(
            title="Test",
            description="desc",
            reason="reason",
            location_name="loc",
            activity_type="咖啡",
            estimated_time="5 hours",  # English format — invalid
            motivation_message="go",
        )
        output = RecommendationOutput(items=[item])
        result = recommendation_validator.validate(output)
        # Should default to "1-2小时"
        assert result.output.items[0].estimated_time == "1-2小时"


class TestRecommendationSpecConstraints:
    """Verify Spec constraint values match test expectations."""

    def test_max_items_is_3(self, registry: SpecRegistry):
        assert registry.get_recommendation_constraints().max_items == 3

    def test_min_items_is_1(self, registry: SpecRegistry):
        assert registry.get_recommendation_constraints().min_items == 1

    def test_required_fields_defined(self, registry: SpecRegistry):
        required = registry.get_recommendation_constraints().required_fields
        assert "title" in required
        assert "description" in required
        assert "reason" in required
        assert "motivation_message" in required

    def test_activity_types_count(self, registry: SpecRegistry):
        types = registry.get_activity_types()
        assert len(types) >= 8  # At least 8 activity types defined
