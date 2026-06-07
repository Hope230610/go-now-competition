"""Route event, UGC feature, user preference, and route plan models for the Emotion Route Engine."""

from __future__ import annotations

import enum

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint, func, text as sa_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, ImmutableRecordMixin
from app.models.mixins import IDMixin, TimestampMixin


class RouteEventType(str, enum.Enum):
    ROUTE_VIEW = "route_view"
    ROUTE_SELECT = "route_select"
    ROUTE_START = "route_start"
    POI_ARRIVE = "poi_arrive"
    ROUTE_COMPLETE = "route_complete"
    ROUTE_ABORT = "route_abort"


class RouteEvent(Base, IDMixin, ImmutableRecordMixin):
    """Append-only route behavior event log."""

    __tablename__ = "route_events"

    __table_args__ = (
        Index("idx_route_events_user", "user_id"),
        Index("idx_route_events_route", "route_id"),
        Index("idx_route_events_type", "event_type"),
        Index("idx_route_events_created", "created_at"),
        {"comment": "Route behavior events (view/select/start/arrive/complete/abort)"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="FK to users",
    )
    route_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Route identifier",
    )
    event_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="route_view/route_select/route_start/poi_arrive/route_complete/route_abort",
    )
    poi_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Associated POI identifier",
    )
    metadata_: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="Flexible event metadata (dwell time, abort reason, etc.)",
    )
    created_at: Mapped[str] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class UGCFeature(Base, IDMixin, TimestampMixin):
    """UGC feature vector for a POI, extracted from user reviews."""

    __tablename__ = "ugc_features"

    __table_args__ = (
        Index("idx_ugc_features_poi", "poi_id"),
        UniqueConstraint("poi_id", name="uq_ugc_features_poi_id"),
        {"comment": "UGC-derived feature vectors per POI"},
    )

    poi_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="POI identifier",
    )
    quiet_score: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5",
        comment="Quietness level 0.0-1.0",
    )
    crowd_score: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5",
        comment="Crowdedness 0.0-1.0 (higher = more crowded)",
    )
    wait_risk: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5",
        comment="Queue/wait risk 0.0-1.0",
    )
    solo_friendly: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5",
        comment="Solo visitor friendliness 0.0-1.0",
    )
    date_friendly: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5",
        comment="Date/couple friendliness 0.0-1.0",
    )
    recovery_value: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5",
        comment="Emotional recovery value 0.0-1.0",
    )
    noise_level: Mapped[float] = mapped_column(
        Float, nullable=False, server_default="0.5",
        comment="Noise level 0.0-1.0 (0=silent, 1=very noisy)",
    )
    source: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default="llm",
        comment="Extraction source: llm/manual/preset",
    )


class UserPreferenceProfile(Base, IDMixin, TimestampMixin):
    """Long-term user preference profile built from route feedback events."""

    __tablename__ = "user_preference_profiles"

    __table_args__ = (
        Index("idx_user_pref_profiles_user", "user_id"),
        UniqueConstraint("user_id", name="uq_user_preference_profiles_user_id"),
        {"comment": "User preference profiles for route personalization"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="FK to users",
    )
    scene_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="scene_type -> float (0.0-1.0) preference scores",
    )
    tag_preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="poi_tag -> float (0.0-1.0) preference scores",
    )
    constraint_tendencies: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="Typical constraint values (budget, walk, queue)",
    )


class PlaceEmotionProfile(Base, IDMixin, TimestampMixin):
    """Emotion Space Map — per-POI emotion and recovery scores."""

    __tablename__ = "place_emotion_profiles"

    __table_args__ = (
        UniqueConstraint("place_id", name="uq_place_emotion_profiles_place_id"),
        Index("idx_place_emotion_profiles_place", "place_id"),
        {"comment": "Emotion and recovery scores per POI for the Emotion Space Map"},
    )

    place_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="FK to place_scenes.public_id or POI identifier",
    )
    emotion_scores: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="8-dim: quiet/social/recovery/novelty/energy/nature/foodie/creative (0-1)",
    )
    recovery_scores: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="5-dim: one score per RecoveryGoal (0-1)",
    )
    scene_tags: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        server_default="[]",
        comment="Scene tag identifiers for this POI",
    )
    source: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        server_default="llm_generated",
        comment="llm_generated/rule_based/manual",
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        server_default="0.5",
        comment="Confidence score 0.0-1.0",
    )


class RoutePlanStatus(str, enum.Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class RoutePlan(Base, IDMixin, TimestampMixin):
    """Persistent route plan with tradeoff analysis results."""

    __tablename__ = "route_plans"

    __table_args__ = (
        Index("idx_route_plans_session_created", "user_session_id", "created_at"),
        {"comment": "Persisted route plans with tradeoff labels"},
    )

    user_session_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Session identifier (UUID from frontend localStorage)",
    )
    emotion_state: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="Emotion context at planning time",
    )
    constraint_json: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default="{}",
        comment="ConstraintSet serialized as JSON",
    )
    tradeoff_labels_json: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        default=None,
        comment="TradeoffEngine results for all routes",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="active",
        comment="active/completed/abandoned",
    )

    stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route_plan",
        cascade="all, delete-orphan",
        order_by="RouteStop.stop_order",
    )


class RouteStop(Base, IDMixin, TimestampMixin):
    """A stop within a persisted route plan."""

    __tablename__ = "route_stops"

    __table_args__ = (
        Index("idx_route_stops_plan_order", "route_plan_id", "stop_order"),
        {"comment": "Stops within a route plan"},
    )

    route_plan_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("route_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    poi_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="POI identifier",
    )
    stop_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Order of this stop in the route (0-indexed)",
    )
    arrival_time: Mapped[str | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
        comment="Estimated arrival time at this stop",
    )
    dwell_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="30",
        comment="Recommended dwell time in minutes",
    )
    transport_mode: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        server_default="walking",
        comment="walking/driving/transit to next stop",
    )
    leg_duration_seconds: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        default=None,
        comment="Travel time to next stop in seconds (from Amap)",
    )
    is_completed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=sa_text("false"),
    )
    skipped_reason: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        default=None,
        comment="Reason for skipping this stop",
    )

    route_plan: Mapped["RoutePlan"] = relationship(back_populates="stops")
