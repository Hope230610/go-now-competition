"""Emotion Route Graph — emotion → goal → scene → poi_tag relationship graph.

Provides a graph-based lookup layer that maps user emotions to recovery goals,
scene types, and POI tags, replacing the flat direct-POI lookup pattern.
"""

from app.domain.emotion_graph.graph import EmotionRouteGraph, GraphQueryResult

__all__ = ["EmotionRouteGraph", "GraphQueryResult"]
