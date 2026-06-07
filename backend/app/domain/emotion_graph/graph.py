"""Emotion Route Graph implementation.

Maps: emotion → RecoveryGoal → scene_types → poi_tags
using in-memory data structures backed by existing domain models.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.services.route_planner.recovery_goal import (
    RecoveryGoal,
    _EMOTION_GOAL_MAP,
    _GOAL_SCENE_AFFINITY,
    _DEFAULT_GOAL,
)
from app.services.route_planner.scene_profile import (
    SCENE_PROFILES,
    SceneProfile,
    score_scene_goal_affinity,
)


@dataclass(frozen=True)
class SceneNode:
    """A scene type with its affinity to a specific RecoveryGoal."""

    scene_type: str
    affinity: float
    poi_tags: tuple[str, ...]


@dataclass(frozen=True)
class GraphQueryResult:
    """Result of querying the Emotion Route Graph."""

    primary_goal: RecoveryGoal
    secondary_goals: tuple[RecoveryGoal, ...]
    scene_nodes: tuple[SceneNode, ...]
    poi_tags: tuple[str, ...]
    confidence: float


# ---------------------------------------------------------------------------
# Scene → POI tag mapping
# Derived from SceneProfile dimensions (high-value dimensions → relevant tags)
# ---------------------------------------------------------------------------

_SCENE_POI_TAGS: dict[str, tuple[str, ...]] = {
    "quiet_cafe": ("quiet", "indoor", "low_crowd", "cozy"),
    "park_bench": ("nature", "quiet", "outdoor", "low_crowd"),
    "bookstore": ("quiet", "indoor", "creative", "low_crowd"),
    "river_walk": ("nature", "outdoor", "scenic", "walk"),
    "viewpoint": ("scenic", "outdoor", "nature", "photo"),
    "art_space": ("creative", "indoor", "cultural", "novel"),
    "indie_shop": ("creative", "novel", "indoor", "browse"),
    "market": ("food", "social", "outdoor", "vibrant"),
    "nature_trail": ("nature", "outdoor", "quiet", "walk"),
    "spa": ("quiet", "indoor", "relax", "low_crowd"),
    "community_space": ("social", "indoor", "casual"),
    "open_square": ("outdoor", "social", "vibrant", "urban"),
}

_FALLBACK_POI_TAGS: tuple[str, ...] = ("quiet", "low_crowd", "indoor")

# Affinity threshold: scenes below this are excluded from the graph result
_MIN_AFFINITY = 0.35


class EmotionRouteGraph:
    """In-memory emotion → goal → scene → poi_tag graph.

    Wraps existing RecoveryGoal mappings and SceneProfile registry
    into a single query interface for the route planning pipeline.
    """

    def __init__(self) -> None:
        self._emotion_goal_map = dict(_EMOTION_GOAL_MAP)
        self._goal_scene_affinity = _GOAL_SCENE_AFFINITY
        self._scene_poi_tags = _SCENE_POI_TAGS

    def query_graph(self, emotion: str) -> GraphQueryResult:
        """Query the graph for an emotion tag.

        Returns primary goal, secondary goals, scene nodes with affinity
        scores, aggregated POI tags, and a confidence score.

        Confidence:
        - >= 0.8 if emotion has a direct mapping
        - <= 0.5 if fallback is used
        - Intermediate if emotion maps but with lower certainty
        """
        emotion_lower = emotion.lower().strip()

        if emotion_lower in self._emotion_goal_map:
            primary = self._emotion_goal_map[emotion_lower]
            confidence = 0.85
        else:
            primary = _DEFAULT_GOAL
            confidence = 0.40

        # Secondary goals: all other goals, ranked by emotion affinity
        all_goals = list(RecoveryGoal)
        secondary = tuple(
            g for g in all_goals
            if g != primary
        )

        # Scene nodes for the primary goal
        goal_affinities = self._goal_scene_affinity.get(primary, {})
        scene_nodes = []
        all_poi_tags: set[str] = set()

        for scene_type, affinity in sorted(
            goal_affinities.items(), key=lambda x: x[1], reverse=True
        ):
            if affinity < _MIN_AFFINITY:
                continue
            tags = self._scene_poi_tags.get(scene_type, _FALLBACK_POI_TAGS)
            scene_nodes.append(
                SceneNode(
                    scene_type=scene_type,
                    affinity=affinity,
                    poi_tags=tags,
                )
            )
            all_poi_tags.update(tags)

        return GraphQueryResult(
            primary_goal=primary,
            secondary_goals=secondary,
            scene_nodes=tuple(scene_nodes),
            poi_tags=tuple(sorted(all_poi_tags)),
            confidence=confidence,
        )

    def get_scene_tags(self, scene_type: str) -> tuple[str, ...]:
        """Get POI tags for a specific scene type."""
        return self._scene_poi_tags.get(scene_type, _FALLBACK_POI_TAGS)


# Module-level singleton
_graph: EmotionRouteGraph | None = None


def get_emotion_route_graph() -> EmotionRouteGraph:
    """Get or create the module-level EmotionRouteGraph singleton."""
    global _graph
    if _graph is None:
        _graph = EmotionRouteGraph()
    return _graph
