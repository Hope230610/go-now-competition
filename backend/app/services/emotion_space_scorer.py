# -*- coding: utf-8 -*-
from __future__ import annotations
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class ScoreBreakdown:
    affinity: dict
    need_match: dict
    atmosphere_fit: dict
    preference: dict
    popularity: dict
    freshness: dict
    distance_decay: float
    confidence: float
    final_score: float

@dataclass(frozen=True)
class ScoredPlace:
    place_id: int
    place_name: str
    scene_id: str | None
    atmosphere_id: str | None
    need_scores: dict | None
    coordinates: tuple[float, float]
    recommendation_score: float
    score_breakdown: ScoreBreakdown

def compute_affinity_score(affinity, has_labels):
    if affinity is not None:
        return max(0.0, min(1.0, affinity))
    return 0.3 if has_labels else 0.0

def compute_need_match_score(u, p):
    if not u or not p:
        return 0.5
    dims = (chr(114)+chr(101)+chr(99)+chr(111)+chr(118)+chr(101)+chr(114)+chr(121),)
    dims = ('recovery','exploration','connection','release')
    ur = [u.get(d, 0.0) for d in dims]
    pr = [p.get(d, 0.0) for d in dims]
    us = sum(ur) or 1.0
    ps = sum(pr) or 1.0
    return max(0.0, min(1.0, sum((a/us)*(b/ps) for a,b in zip(ur,pr))))

def compute_atmosphere_fit(group, reqs, secondary=None):
    if not group or not reqs:
        return 0.5
    pm = 1.0 if group in reqs else 0.0
    sm = 0.0
    if secondary:
        for s in secondary:
            if s.get('group') in reqs:
                sm += s.get('weight', 0.0)
        sm = min(1.0, sm)
    return pm * 0.8 + sm * 0.2

def compute_distance_decay(km, lam=0.3):
    if km is None:
        return 1.0
    return math.exp(-lam * max(0.0, km))

def compute_preference_weight(v):
    return 0.5 if v is None else max(0.0, min(1.0, v))

def compute_popularity(v):
    return 0.3 if v is None else max(0.0, min(1.0, v))

def compute_freshness(v):
    return 0.8 if v is None else max(0.0, min(1.0, v))

class EmotionSpaceScorer:
    DEFAULT_WEIGHTS = {
        'affinity': 0.25, 'need_match': 0.20, 'atmosphere_fit': 0.15,
        'preference': 0.15, 'popularity': 0.10, 'freshness': 0.10,
    }
    def __init__(self, weights=None):
        self._w = weights or self.DEFAULT_WEIGHTS.copy()

    def score_candidate(self, *, place_id, place_name, scene_id=None,
                        atmosphere_id=None, place_atmosphere_group=None,
                        secondary_atmospheres=None, place_need_scores=None,
                        coordinates, place_scenes_affinity=None,
                        has_emotion_labels=False, user_need_vector=None,
                        scene_atmosphere_requirements=None,
                        preference_signal_strength=None, popularity_score=None,
                        anti_repetition_score=None, distance_km=None, confidence=1.0):
        comps = {
            'affinity': compute_affinity_score(place_scenes_affinity, has_emotion_labels),
            'need_match': compute_need_match_score(user_need_vector, place_need_scores),
            'atmosphere_fit': compute_atmosphere_fit(place_atmosphere_group, scene_atmosphere_requirements, secondary_atmospheres),
            'preference': compute_preference_weight(preference_signal_strength),
            'popularity': compute_popularity(popularity_score),
            'freshness': compute_freshness(anti_repetition_score),
        }
        raw = sum(comps[d] * self._w.get(d, 0.0) for d in comps)
        dd = compute_distance_decay(distance_km)
        final = raw * dd * confidence
        def _bd(dim):
            v = comps[dim]; w = self._w.get(dim, 0.0)
            return {'value': v, 'weight': w, 'contribution': v * w}
        bd = ScoreBreakdown(
            affinity=_bd('affinity'), need_match=_bd('need_match'),
            atmosphere_fit=_bd('atmosphere_fit'), preference=_bd('preference'),
            popularity=_bd('popularity'), freshness=_bd('freshness'),
            distance_decay=dd, confidence=confidence, final_score=round(final, 6))
        return ScoredPlace(
            place_id=place_id, place_name=place_name, scene_id=scene_id,
            atmosphere_id=atmosphere_id, need_scores=place_need_scores,
            coordinates=coordinates, recommendation_score=round(final, 6),
            score_breakdown=bd)

    def score_candidates(self, candidates, limit=10, min_score=0.1):
        scored = [self.score_candidate(**c) for c in candidates]
        scored = [s for s in scored if s.recommendation_score >= min_score]
        scored.sort(key=lambda s: s.recommendation_score, reverse=True)
        return scored[:limit]

class AdaptiveScoringService(EmotionSpaceScorer):
    GOVERNANCE_CEILING = 0.40
    def __init__(self, weights=None, behavioral_state=None):
        super().__init__(weights)
        self._bs = behavioral_state or {}
        self._adjust()
    def _adjust(self):
        if self._bs.get('resistance_level', 0.0) > 0.7:
            self._w['affinity'] = min(0.30, self.GOVERNANCE_CEILING)
            self._w['freshness'] = 0.05
        if self._bs.get('archetype_repetition', 0) >= 3:
            self._w['freshness'] = min(0.20, self.GOVERNANCE_CEILING)
        for d in self._w:
            self._w[d] = min(self._w[d], self.GOVERNANCE_CEILING)
