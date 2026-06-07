"""ScoringService — deterministic recommendation scoring (P3.1 upgraded).

Computes scores for candidate archetypes using weighted sum:
  emotion_match (0.25) + scenario_fit (0.20) + behavioral_freshness (0.15)
  + diversity_recovery (0.15) + novelty_elasticity (0.10) + context_relevance (0.10)
  - repetition_penalty (0.0-0.15) - fatigue_risk (0.0-0.10)

This is NOT a learning system. Weights are fixed domain knowledge.
Freshness and fatigue components come from FreshnessService and BehaviorState.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import structlog

from app.spec.runtime.context import PipelineContext

logger = structlog.get_logger(__name__)

WEIGHTS = {
    "emotion_match": 0.25,
    "scenario_fit": 0.20,
    "behavioral_freshness": 0.15,
    "diversity_recovery": 0.12,
    "novelty_elasticity": 0.08,
    "context_relevance": 0.08,
    "emotion_tag_fit": 0.07,
}

MIN_DATA_POINTS = 10
BEHAVIORAL_FRESHNESS_MAX = 0.15
REPETITION_PENALTY_MAX = 0.15
FATIGUE_RISK_MAX = 0.10


@dataclass
class ScoredCandidate:
    archetype_id: str
    archetype_name: str
    total_score: float
    components: dict[str, float] = field(default_factory=dict)


class ScoringService:
    """Deterministic scoring for archetype candidates.

    Supports:
    - InterventionProfile-aware weight adjustments (Behavior Control Layer v1)
    - FreshnessAdjustment for anti-repetition (P3.1)
    """

    def __init__(
        self,
        success_rate: float | None = None,
        place_type_success: dict[str, float] | None = None,
        freshness_adjustment=None,
    ) -> None:
        self._success_rate = success_rate
        self._place_type_success = place_type_success or {}
        self._freshness = freshness_adjustment

    def score_candidates(
        self,
        candidates: list[dict],
        context: PipelineContext,
        intervention_profile=None,
    ) -> list[ScoredCandidate]:
        """Score and rank candidate archetypes.

        candidates: list of dicts from space_matching.ranked_archetypes
        intervention_profile: optional InterventionProfile for policy-aware scoring
        Returns: sorted list of ScoredCandidate (highest first)
        """
        weights = WEIGHTS.copy()
        bh_freshness_max = BEHAVIORAL_FRESHNESS_MAX

        # Behavior Control Layer v1: adjust weights from InterventionProfile
        if intervention_profile is not None:
            if getattr(intervention_profile, "novelty_boost", 0) > 0:
                weights["novelty_elasticity"] += intervention_profile.novelty_boost
            if getattr(intervention_profile, "memory_weight", 0) > 0.5:
                bh_freshness_max = 0.20
            if getattr(intervention_profile, "info_density", 2) <= 1:
                weights["diversity_recovery"] = 0.05
            if getattr(intervention_profile, "action_weight", 0.5) > 0.6:
                weights["emotion_match"] += 0.05

        # P3.1: Freshness adjustments
        repetition_penalty = 0.0
        fatigue_risk = 0.0
        if self._freshness is not None:
            repetition_penalty = getattr(
                self._freshness, "repetition_penalty", 0.0
            )

        # Fatigue risk from behavior state
        if context.user_behavior_state is not None:
            fatigue = getattr(context.user_behavior_state, "fatigue_level", 0.0)
            if fatigue > 0.5:
                fatigue_risk = min(
                    (fatigue - 0.5) / 0.5 * FATIGUE_RISK_MAX,
                    FATIGUE_RISK_MAX,
                )

        # Initialize emotion_tag_scorer for dynamic tag scoring
        tag_scorer = None
        try:
            from app.services.scoring.emotion_tag_scorer import EmotionTagScorer
            tag_scorer = EmotionTagScorer()
        except ImportError:
            pass

        scored = []
        seen_types: list[str] = []

        for candidate in candidates:
            arch_id = candidate.get("archetype_id", "")
            arch_name = candidate.get("archetype_name_zh", "")
            total_raw = candidate.get("total_score", 0)

            emotion_match = self._normalize_emotion_match(total_raw)
            scenario_fit = self._compute_scenario_fit(context)
            behavioral_freshness = self._compute_behavioral_freshness(
                arch_id, candidate, bh_freshness_max
            )
            diversity_recovery = self._compute_diversity_recovery(
                arch_id, candidate
            )
            novelty_elasticity = self._compute_novelty_elasticity(
                arch_id, context
            )
            context_rel = self._compute_context_relevance(context)

            # Dynamic emotion tag fit (place_emotion_tags × user emotion)
            emotion_tag_fit = 0.5
            if tag_scorer is not None:
                try:
                    # Get contextual_attrs from candidate tags if available
                    tags = candidate.get("tags", {})
                    contextual_attrs = None
                    if isinstance(tags, dict):
                        contextual_attrs = tags.get("contextual_attrs")
                    emotion_label = ""
                    if context.emotion_analysis:
                        emotion_label = context.emotion_analysis.primary_emotion or ""
                    if contextual_attrs and emotion_label:
                        fit_result = tag_scorer.compute_fit(
                            contextual_attrs=contextual_attrs,
                            emotion=emotion_label,
                        )
                        emotion_tag_fit = fit_result.fit_score
                except Exception:
                    pass  # Graceful degradation to neutral

            activity_type = self._infer_activity_type(arch_id)

            total = (
                weights["emotion_match"] * emotion_match
                + weights["scenario_fit"] * scenario_fit
                + weights["behavioral_freshness"] * behavioral_freshness
                + weights["diversity_recovery"] * diversity_recovery
                + weights["novelty_elasticity"] * novelty_elasticity
                + weights["context_relevance"] * context_rel
                + weights["emotion_tag_fit"] * emotion_tag_fit
                - repetition_penalty
                - fatigue_risk
            )

            scored.append(ScoredCandidate(
                archetype_id=arch_id,
                archetype_name=arch_name,
                total_score=round(max(0.0, total), 4),
                components={
                    "emotion_match": round(emotion_match, 4),
                    "scenario_fit": round(scenario_fit, 4),
                    "behavioral_freshness": round(behavioral_freshness, 4),
                    "diversity_recovery": round(diversity_recovery, 4),
                    "novelty_elasticity": round(novelty_elasticity, 4),
                    "context_relevance": round(context_rel, 4),
                    "emotion_tag_fit": round(emotion_tag_fit, 4),
                    "repetition_penalty": round(repetition_penalty, 4),
                    "fatigue_risk": round(fatigue_risk, 4),
                    "total": round(max(0.0, total), 4),
                },
            ))

        scored.sort(key=lambda c: c.total_score, reverse=True)
        return scored

    def _normalize_emotion_match(self, raw_score: int) -> float:
        """Normalize space matching score (integer) to 0.0-1.0."""
        # Space matching scores are typically 0-15 range
        max_expected = 15.0
        return min(raw_score / max_expected, 1.0) if max_expected > 0 else 0.0

    def _compute_scenario_fit(self, context: PipelineContext) -> float:
        """Compute scenario fit from existing pipeline output."""
        if context.scenario_result is None:
            return 0.5
        return context.scenario_result.confidence

    def _compute_behavioral_freshness(
        self,
        arch_id: str,
        candidate: dict,
        bh_freshness_max: float = BEHAVIORAL_FRESHNESS_MAX,
    ) -> float:
        """Compute behavioral_freshness from success_rate × diversity × novelty.

        Replaces history_boost. Combines feedback success with diversity signal.
        """
        activity_type = candidate.get("tags", {})
        if isinstance(activity_type, dict):
            activity_type = activity_type.get("activity_type")
        elif isinstance(activity_type, list) and activity_type:
            activity_type = activity_type[0]
        if not activity_type:
            activity_type = self._infer_activity_type(arch_id)

        # Get per-place_type success rate
        place_rate = self._place_type_success.get(activity_type)
        success = place_rate if place_rate is not None else self._success_rate
        if success is None:
            success = 0.5  # neutral default

        # Factor in diversity from freshness adjustment
        diversity = 0.5  # neutral default
        if self._freshness is not None:
            diversity = getattr(self._freshness, "diversity_entropy", 0.5)

        return success * diversity * bh_freshness_max

    def _compute_diversity_recovery(
        self,
        arch_id: str,
        candidate: dict,
    ) -> float:
        """Compute diversity_recovery boost for underrepresented types.

        Gives a boost to candidates whose activity_type is underrepresented
        in recent history, encouraging diversity recovery.
        """
        activity_type = self._infer_activity_type(arch_id)

        # If no place_type_success data, return neutral
        if not self._place_type_success:
            return 0.5

        # Find the least-represented type
        min_rate = min(self._place_type_success.values()) if self._place_type_success else 0.0
        max_rate = max(self._place_type_success.values()) if self._place_type_success else 1.0

        this_rate = self._place_type_success.get(activity_type, 0.0)

        # Boost if this type has lower success rate (underrepresented)
        if max_rate > min_rate:
            normalized = (this_rate - min_rate) / (max_rate - min_rate)
            return 1.0 - normalized  # invert: low success → high recovery boost
        return 0.5

    def _compute_novelty_elasticity(
        self,
        archetype_id: str,
        context: PipelineContext,
    ) -> float:
        """Compute novelty elasticity from freshness adjustment or simple check."""
        if self._freshness is not None:
            return getattr(self._freshness, "novelty_elasticity", 0.5)

        # Fallback: simple novelty based on selected candidates
        selected = context.selected_candidates or []
        if archetype_id in selected:
            return 0.3
        return 0.7

    def _compute_context_relevance(self, context: PipelineContext) -> float:
        """Use scenario confidence as context relevance."""
        if context.scenario_result is None:
            return 0.5
        return context.scenario_result.confidence

    def _infer_activity_type(self, archetype_id: str) -> str:
        """Map archetype_id to a rough activity type for diversity."""
        mapping = {
            "nature_escape": "outdoor",
            "cafe_retreat": "indoor",
            "creative_space": "indoor",
            "gentle_movement": "outdoor",
            "comfort_zone": "indoor",
            "social_gentle": "social",
            "restorative": "indoor",
            "mindful_outdoor": "outdoor",
        }
        return mapping.get(archetype_id, "unknown")


# ---------------------------------------------------------------------------
# Adaptive Scoring Service (P3.2)
# ---------------------------------------------------------------------------

# Confidence threshold below which signals are ignored
SIGNAL_CONFIDENCE_THRESHOLD = 0.3
# Linear scale range for partial influence
SIGNAL_CONFIDENCE_CEILING = 0.7

# New scoring dimensions and their default weights
ADAPTIVE_DIMENSIONS = {
    "preference_affinity": 0.10,
    "behavioral_alignment": 0.05,
    "recovery_compatibility": 0.05,
    "decision_friction": -0.05,  # negative = penalty
}

# Weight adjustment bounds (±50% of original)
WEIGHT_ADJUSTMENT_FLOOR = 0.5
WEIGHT_ADJUSTMENT_CEILING = 1.5


class AdaptiveScoringService:
    """Preference-aware scoring engine extending base ScoringService.

    Adds 4 new scoring dimensions (preference_affinity, behavioral_alignment,
    recovery_compatibility, decision_friction) modulated by preference signals.
    Falls back to fixed weights when PreferenceProfile is empty.

    Governance: backward compatible — cold start produces identical results
    to base ScoringService. All weight adjustments are bounded and logged.
    """

    def __init__(
        self,
        base_scoring: ScoringService,
        preference_profile=None,
        behavioral_state: str | None = None,
        momentum: float = 0.0,
        capabilities=None,
    ):
        """Initialize adaptive scoring.

        Args:
            base_scoring: the base ScoringService instance
            preference_profile: PreferenceProfile (or None for cold start)
            behavioral_state: current behavioral state label
            momentum: momentum value from BehaviorAggregator
            capabilities: CapabilityPermissions for governance enforcement
        """
        self._base = base_scoring
        self._profile = preference_profile
        self._state = behavioral_state
        self._momentum = momentum
        self._capabilities = capabilities

    def score_candidates(
        self,
        candidates: list[dict],
        context: PipelineContext,
        intervention_profile=None,
    ) -> list[ScoredCandidate]:
        """Score and rank candidates with adaptive weight modulation.

        When no preference profile is available, delegates to base scoring.
        Governance: blocks adaptive scoring when LEARN or PERSONALIZE is revoked.
        """
        # P3-C: Governance capability gate
        if self._capabilities is not None:
            if not self._capabilities.LEARN or not self._capabilities.PERSONALIZE:
                return self._base.score_candidates(
                    candidates, context, intervention_profile
                )

        if self._profile is None or not self._profile.signals:
            return self._base.score_candidates(
                candidates, context, intervention_profile
            )

        # Compute adaptive weights
        base_weights = WEIGHTS.copy()
        adaptive_weights = self._compute_adaptive_weights(base_weights)

        # Get base scoring components (reuse base computation methods)
        repetition_penalty = 0.0
        fatigue_risk = 0.0
        if self._base._freshness is not None:
            repetition_penalty = getattr(
                self._base._freshness, "repetition_penalty", 0.0
            )

        bh_freshness_max = BEHAVIORAL_FRESHNESS_MAX
        if intervention_profile is not None:
            if getattr(intervention_profile, "memory_weight", 0) > 0.5:
                bh_freshness_max = 0.20

        if context.user_behavior_state is not None:
            fatigue = getattr(context.user_behavior_state, "fatigue_level", 0.0)
            if fatigue > 0.5:
                fatigue_risk = min(
                    (fatigue - 0.5) / 0.5 * FATIGUE_RISK_MAX,
                    FATIGUE_RISK_MAX,
                )

        scored = []
        for candidate in candidates:
            arch_id = candidate.get("archetype_id", "")
            arch_name = candidate.get("archetype_name_zh", "")
            total_raw = candidate.get("total_score", 0)

            # Base dimensions
            emotion_match = self._base._normalize_emotion_match(total_raw)
            scenario_fit = self._base._compute_scenario_fit(context)
            behavioral_freshness = self._base._compute_behavioral_freshness(
                arch_id, candidate, bh_freshness_max
            )
            diversity_recovery = self._base._compute_diversity_recovery(
                arch_id, candidate
            )
            novelty_elasticity = self._base._compute_novelty_elasticity(
                arch_id, context
            )
            context_rel = self._base._compute_context_relevance(context)

            # Dynamic emotion tag fit
            emotion_tag_fit = 0.5
            try:
                from app.services.scoring.emotion_tag_scorer import EmotionTagScorer
                tag_scorer = EmotionTagScorer()
                tags = candidate.get("tags", {})
                contextual_attrs = tags.get("contextual_attrs") if isinstance(tags, dict) else None
                emotion_label = context.emotion_analysis.primary_emotion if context.emotion_analysis else ""
                if contextual_attrs and emotion_label:
                    emotion_tag_fit = tag_scorer.compute_fit(contextual_attrs, emotion_label).fit_score
            except Exception:
                pass

            # New adaptive dimensions
            pref_affinity = self._compute_preference_affinity(arch_id)
            behav_alignment = self._compute_behavioral_alignment(arch_id)
            recovery_compat = self._compute_recovery_compatibility(arch_id)
            decision_friction = self._compute_decision_friction(
                arch_id, len(candidates)
            )

            total = (
                adaptive_weights["emotion_match"] * emotion_match
                + adaptive_weights["scenario_fit"] * scenario_fit
                + adaptive_weights["behavioral_freshness"] * behavioral_freshness
                + adaptive_weights["diversity_recovery"] * diversity_recovery
                + adaptive_weights["novelty_elasticity"] * novelty_elasticity
                + adaptive_weights["context_relevance"] * context_rel
                + adaptive_weights.get("emotion_tag_fit", 0.07) * emotion_tag_fit
                + adaptive_weights["preference_affinity"] * pref_affinity
                + adaptive_weights["behavioral_alignment"] * behav_alignment
                + adaptive_weights["recovery_compatibility"] * recovery_compat
                + adaptive_weights["decision_friction"] * abs(decision_friction)
                - repetition_penalty
                - fatigue_risk
            )

            scored.append(ScoredCandidate(
                archetype_id=arch_id,
                archetype_name=arch_name,
                total_score=round(max(0.0, total), 4),
                components={
                    "emotion_match": round(emotion_match, 4),
                    "scenario_fit": round(scenario_fit, 4),
                    "behavioral_freshness": round(behavioral_freshness, 4),
                    "diversity_recovery": round(diversity_recovery, 4),
                    "novelty_elasticity": round(novelty_elasticity, 4),
                    "context_relevance": round(context_rel, 4),
                    "emotion_tag_fit": round(emotion_tag_fit, 4),
                    "preference_affinity": round(pref_affinity, 4),
                    "behavioral_alignment": round(behav_alignment, 4),
                    "recovery_compatibility": round(recovery_compat, 4),
                    "decision_friction": round(decision_friction, 4),
                    "repetition_penalty": round(repetition_penalty, 4),
                    "fatigue_risk": round(fatigue_risk, 4),
                    "total": round(max(0.0, total), 4),
                    "adaptive_weights": {
                        k: round(v, 4) for k, v in adaptive_weights.items()
                    },
                },
            ))

        scored.sort(key=lambda c: c.total_score, reverse=True)
        return scored

    def _get_signal_value(self, key: str, default: float = 0.5) -> float:
        """Get a signal value from the profile, default if not found."""
        if self._profile is None:
            return default
        for s in self._profile.signals:
            if s.signal_key == key:
                return s.value
        return default

    def _get_signal_confidence(self, key: str) -> float:
        """Get a signal's confidence from the profile, 0.0 if not found."""
        if self._profile is None:
            return 0.0
        for s in self._profile.signals:
            if s.signal_key == key:
                return s.confidence
        return 0.0

    def _confidence_scale(self, key: str) -> float:
        """Compute confidence-gated scaling factor for a signal.

        Below threshold (0.3): returns 0.0 (signal ignored)
        Between 0.3 and 0.7: linear scale 0.0 to 1.0
        Above 0.7: returns 1.0 (full influence)
        """
        conf = self._get_signal_confidence(key)
        if conf < SIGNAL_CONFIDENCE_THRESHOLD:
            return 0.0
        if conf >= SIGNAL_CONFIDENCE_CEILING:
            return 1.0
        return (conf - SIGNAL_CONFIDENCE_THRESHOLD) / (
            SIGNAL_CONFIDENCE_CEILING - SIGNAL_CONFIDENCE_THRESHOLD
        )

    def _compute_adaptive_weights(self, base_weights: dict[str, float]) -> dict[str, float]:
        """Compute preference-modulated weights with bounds and normalization."""
        adjusted = base_weights.copy()

        # Environment preference modulation
        indoor_scale = self._confidence_scale("indoor_affinity")
        if indoor_scale > 0:
            indoor_val = self._get_signal_value("indoor_affinity")
            boost = indoor_val * indoor_scale * 0.05
            adjusted["emotion_match"] = min(
                base_weights["emotion_match"] * WEIGHT_ADJUSTMENT_CEILING,
                base_weights["emotion_match"] + boost,
            )

        # Exploration tendency → boost novelty_elasticity
        explore_scale = self._confidence_scale("exploration_tendency")
        if explore_scale > 0:
            explore_val = self._get_signal_value("exploration_tendency")
            boost = explore_val * explore_scale * 0.05
            adjusted["novelty_elasticity"] = min(
                base_weights["novelty_elasticity"] * WEIGHT_ADJUSTMENT_CEILING,
                base_weights["novelty_elasticity"] + boost,
            )

        # Choice overload → reduce diversity
        overload_scale = self._confidence_scale("choice_overload_sensitivity")
        if overload_scale > 0:
            overload_val = self._get_signal_value("choice_overload_sensitivity")
            reduction = overload_val * overload_scale * 0.1
            adjusted["diversity_recovery"] = max(
                base_weights["diversity_recovery"] * WEIGHT_ADJUSTMENT_FLOOR,
                base_weights["diversity_recovery"] - reduction,
            )

        # Apply floor/ceiling to all base weights
        for key in adjusted:
            if key in base_weights:
                adjusted[key] = max(
                    base_weights[key] * WEIGHT_ADJUSTMENT_FLOOR,
                    min(base_weights[key] * WEIGHT_ADJUSTMENT_CEILING, adjusted[key]),
                )

        # Normalize base weights to sum to 1.0
        base_sum = sum(v for k, v in adjusted.items() if k in base_weights)
        if base_sum > 0:
            for key in base_weights:
                adjusted[key] = adjusted[key] / base_sum

        return adjusted

    def _compute_preference_affinity(self, archetype_id: str) -> float:
        """Measure candidate alignment with user's environment preferences."""
        activity_type = self._base._infer_activity_type(archetype_id)

        affinity_map = {
            "indoor": "indoor_affinity",
            "outdoor": "outdoor_affinity",
            "social": "social_space_affinity",
        }
        signal_key = affinity_map.get(activity_type)
        if signal_key is None:
            return 0.5

        scale = self._confidence_scale(signal_key)
        if scale == 0:
            return 0.5

        value = self._get_signal_value(signal_key)
        return 0.5 + scale * (value - 0.5)

    def _compute_behavioral_alignment(self, archetype_id: str) -> float:
        """Measure candidate alignment with decision style and recovery patterns."""
        score = 0.5

        explore_scale = self._confidence_scale("exploration_tendency")
        if explore_scale > 0:
            explore_val = self._get_signal_value("exploration_tendency")
            if explore_val > 0.6:
                score += explore_scale * 0.15

        routine_scale = self._confidence_scale("routine_dependence")
        if routine_scale > 0:
            routine_val = self._get_signal_value("routine_dependence")
            if routine_val > 0.6:
                score -= routine_scale * 0.1

        return max(0.0, min(1.0, score))

    def _compute_recovery_compatibility(self, archetype_id: str) -> float:
        """Score candidates against recovery patterns when state is frozen/resistant."""
        if self._state not in ("frozen", "resistant"):
            return 0.5

        sol_scale = self._confidence_scale("solitude_recovery")
        if sol_scale == 0:
            return 0.5

        activity_type = self._base._infer_activity_type(archetype_id)
        low_stim = {"indoor"}
        sol_val = self._get_signal_value("solitude_recovery")

        if activity_type in low_stim and sol_val > 0.5:
            return 0.5 + sol_scale * (sol_val - 0.5) * 0.8
        return 0.5

    def _compute_decision_friction(self, archetype_id: str, total_candidates: int) -> float:
        """Penalize candidates when hesitation is high and many choices exist."""
        hes_scale = self._confidence_scale("hesitation_tendency")
        if hes_scale == 0:
            return 0.0

        hes_val = self._get_signal_value("hesitation_tendency")
        if hes_val < 0.3:
            return 0.0

        extra = max(0, total_candidates - 2)
        penalty = extra * 0.05 * hes_val * hes_scale
        return -min(0.15, penalty)
