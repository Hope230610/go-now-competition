"""BehaviorPolicyLog — audit trail for intervention policy decisions.

One row per session. Records the full decision snapshot at pipeline time,
then backfills outcome fields (went_outcome, satisfaction, mood_after)
when feedback is submitted.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, Column, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import relationship

from app.models.base import Base
from app.models.mixins import ImmutableMixin


class BehaviorPolicyLog(Base, ImmutableMixin):
    """Per-session policy decision record."""

    __tablename__ = "behavior_policy_logs"

    id = Column(BigInteger, primary_key=True)
    session_id = Column(
        BigInteger,
        nullable=False,
        index=True,
    )
    user_id = Column(
        BigInteger,
        nullable=False,
        index=True,
    )

    # -- Behavior probability snapshot --
    p_go_out = Column(Float, nullable=True)
    p_stay_home = Column(Float, nullable=True)
    p_delay_action = Column(Float, nullable=True)
    probability_confidence = Column(Float, nullable=True)
    signal_quality = Column(String(20), nullable=True)

    # -- Policy decision --
    policy = Column(String(30), nullable=False)
    policy_source = Column(String(20), nullable=False, default="rule")
    strength = Column(Float, nullable=False, default=0.5)

    # -- Behavior state snapshot --
    behavior_state = Column(String(30), nullable=True)
    momentum = Column(Float, nullable=True)
    resistance_level = Column(Float, nullable=True)
    activation_capacity = Column(Float, nullable=True)
    success_signal = Column(Float, nullable=True)
    fatigue_level = Column(Float, nullable=True)

    # -- Emotion snapshot --
    emotion_primary = Column(String(30), nullable=True)
    emotion_intensity = Column(Float, nullable=True)
    emotion_valence = Column(Float, nullable=True)

    # -- Experiment context --
    experiment_id = Column(String(100), nullable=True)
    experiment_variant = Column(String(50), nullable=True)

    # -- Execution info --
    pipeline_path = Column(String(20), nullable=True)  # full | silent
    steps_skipped = Column(ARRAY(Text), nullable=True)

    # -- Action Intent Layer v1 --
    action_intent_type = Column(String(20), nullable=True)  # go_out | stay | unknown
    action_intent_matched_pattern = Column(String(100), nullable=True)
    recommendation_required = Column(Boolean, nullable=True)

    # -- Outcome (backfilled on feedback) --
    went_outcome = Column(Boolean, nullable=True)
    satisfaction = Column(Integer, nullable=True)
    mood_after = Column(String(20), nullable=True)
