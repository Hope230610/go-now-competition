"""Recovery Sequence Domain Model — four-phase emotional recovery curves.

Maps emotion states to structured recovery sequences that serve as
hard constraints for the LLM Route Planner. Each curve defines the
phases a user should progress through for emotional recovery.

These models formalize and extend the RecoveryProfile dataclass in
route_planner/recovery_sequences.py — they do NOT replace it.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass


class RecoveryPhase(str, enum.Enum):
    """Phases in an emotional recovery sequence."""
    REST = "rest"
    RELEASE = "release"
    CALM = "calm"
    RETURN = "return"
    EXPLORE = "explore"
    COMFORT = "comfort"
    IMMERSE = "immerse"
    INTERACT = "interact"
    ENJOY = "enjoy"


@dataclass(frozen=True)
class PhaseConstraint:
    """Constraints for a single phase in the recovery sequence."""
    phase: RecoveryPhase
    emotion_target: str
    scene_affinity: dict[str, float]
    duration_ratio: float
    transition_signal: str


@dataclass(frozen=True)
class RecoverySequenceDomain:
    """A complete recovery sequence with phase constraints."""
    name: str
    phases: tuple[PhaseConstraint, ...]
    description: str


# ---------------------------------------------------------------------------
# Predefined recovery curves — mapped from existing 16 emotion tags
# ---------------------------------------------------------------------------

STRESS_RECOVERY = RecoverySequenceDomain(
    name="stress_recovery",
    description="从压力状态恢复：先释放积压的能量，再舒缓平静，最后回归",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.RELEASE,
            emotion_target="释放身体和心理的紧张感",
            scene_affinity={
                "quiet_cafe": 0.3, "park_bench": 0.5, "bookstore": 0.2,
                "river_walk": 0.7, "viewpoint": 0.6, "art_space": 0.4,
                "indie_shop": 0.3, "market": 0.2, "nature_trail": 0.8,
                "spa": 0.9, "community_space": 0.2, "open_square": 0.5,
            },
            duration_ratio=0.4,
            transition_signal="呼吸变深，身体不再紧绷",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.CALM,
            emotion_target="让心情平静下来",
            scene_affinity={
                "quiet_cafe": 0.9, "park_bench": 0.85, "bookstore": 0.7,
                "river_walk": 0.8, "viewpoint": 0.7, "art_space": 0.4,
                "indie_shop": 0.3, "market": 0.1, "nature_trail": 0.8,
                "spa": 0.9, "community_space": 0.2, "open_square": 0.3,
            },
            duration_ratio=0.4,
            transition_signal="思绪不再纷乱，能专注当下",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.RETURN,
            emotion_target="带着平静的状态回归",
            scene_affinity={
                "quiet_cafe": 0.6, "park_bench": 0.5, "bookstore": 0.5,
                "river_walk": 0.6, "viewpoint": 0.7, "art_space": 0.5,
                "indie_shop": 0.5, "market": 0.3, "nature_trail": 0.4,
                "spa": 0.3, "community_space": 0.4, "open_square": 0.5,
            },
            duration_ratio=0.2,
            transition_signal="感觉可以重新面对生活",
        ),
    ),
)

ENERGY_RECOVERY = RecoverySequenceDomain(
    name="energy_recovery",
    description="从疲劳状态恢复：先充分休息，再在舒缓环境中恢复精力",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.REST,
            emotion_target="给身体和大脑充分的休息",
            scene_affinity={
                "quiet_cafe": 0.9, "park_bench": 0.7, "bookstore": 0.6,
                "river_walk": 0.3, "viewpoint": 0.4, "art_space": 0.2,
                "indie_shop": 0.2, "market": 0.05, "nature_trail": 0.3,
                "spa": 0.95, "community_space": 0.1, "open_square": 0.1,
            },
            duration_ratio=0.5,
            transition_signal="不再感觉沉重",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.CALM,
            emotion_target="在安静环境中慢慢恢复精力",
            scene_affinity={
                "quiet_cafe": 0.8, "park_bench": 0.9, "bookstore": 0.5,
                "river_walk": 0.8, "viewpoint": 0.7, "art_space": 0.3,
                "indie_shop": 0.3, "market": 0.1, "nature_trail": 0.85,
                "spa": 0.8, "community_space": 0.2, "open_square": 0.3,
            },
            duration_ratio=0.3,
            transition_signal="身体感觉轻松了一些",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.RETURN,
            emotion_target="带着恢复的精力回归日常",
            scene_affinity={
                "quiet_cafe": 0.5, "park_bench": 0.4, "bookstore": 0.5,
                "river_walk": 0.5, "viewpoint": 0.6, "art_space": 0.5,
                "indie_shop": 0.5, "market": 0.3, "nature_trail": 0.4,
                "spa": 0.2, "community_space": 0.4, "open_square": 0.5,
            },
            duration_ratio=0.2,
            transition_signal="有精力做接下来的事",
        ),
    ),
)

CALM_RECOVERY = RecoverySequenceDomain(
    name="calm_recovery",
    description="从焦虑/overwhelmed 状态恢复：先舒缓安抚，再通过轻度活动恢复",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.CALM,
            emotion_target="安抚焦虑的情绪",
            scene_affinity={
                "quiet_cafe": 0.9, "park_bench": 0.85, "bookstore": 0.7,
                "river_walk": 0.8, "viewpoint": 0.6, "art_space": 0.3,
                "indie_shop": 0.2, "market": 0.05, "nature_trail": 0.9,
                "spa": 0.95, "community_space": 0.1, "open_square": 0.2,
            },
            duration_ratio=0.5,
            transition_signal="心跳恢复正常，思绪不再混乱",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.RELEASE,
            emotion_target="通过轻度活动释放残余紧张",
            scene_affinity={
                "quiet_cafe": 0.4, "park_bench": 0.5, "bookstore": 0.3,
                "river_walk": 0.8, "viewpoint": 0.7, "art_space": 0.5,
                "indie_shop": 0.4, "market": 0.3, "nature_trail": 0.8,
                "spa": 0.5, "community_space": 0.3, "open_square": 0.5,
            },
            duration_ratio=0.3,
            transition_signal="感觉身体舒展了",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.RETURN,
            emotion_target="带着平静回归",
            scene_affinity={
                "quiet_cafe": 0.6, "park_bench": 0.5, "bookstore": 0.5,
                "river_walk": 0.5, "viewpoint": 0.6, "art_space": 0.5,
                "indie_shop": 0.5, "market": 0.3, "nature_trail": 0.4,
                "spa": 0.3, "community_space": 0.4, "open_square": 0.5,
            },
            duration_ratio=0.2,
            transition_signal="可以面对接下来的挑战",
        ),
    ),
)

STIMULATION_CURVE = RecoverySequenceDomain(
    name="stimulation_curve",
    description="从无聊/烦躁状态恢复：先探索新鲜事物，再沉浸在有趣的体验中",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.EXPLORE,
            emotion_target="打破无聊感，激发好奇心",
            scene_affinity={
                "quiet_cafe": 0.2, "park_bench": 0.2, "bookstore": 0.6,
                "river_walk": 0.5, "viewpoint": 0.7, "art_space": 0.9,
                "indie_shop": 0.85, "market": 0.8, "nature_trail": 0.6,
                "spa": 0.1, "community_space": 0.5, "open_square": 0.6,
            },
            duration_ratio=0.4,
            transition_signal="对周围事物产生兴趣",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.IMMERSE,
            emotion_target="沉浸在有趣的体验中",
            scene_affinity={
                "quiet_cafe": 0.3, "park_bench": 0.2, "bookstore": 0.7,
                "river_walk": 0.5, "viewpoint": 0.6, "art_space": 0.9,
                "indie_shop": 0.7, "market": 0.8, "nature_trail": 0.6,
                "spa": 0.3, "community_space": 0.7, "open_square": 0.5,
            },
            duration_ratio=0.4,
            transition_signal="时间过得很快，心情变好",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.ENJOY,
            emotion_target="享受探索后的满足感",
            scene_affinity={
                "quiet_cafe": 0.6, "park_bench": 0.4, "bookstore": 0.5,
                "river_walk": 0.6, "viewpoint": 0.7, "art_space": 0.5,
                "indie_shop": 0.5, "market": 0.5, "nature_trail": 0.5,
                "spa": 0.3, "community_space": 0.5, "open_square": 0.5,
            },
            duration_ratio=0.2,
            transition_signal="感觉充实，不无聊了",
        ),
    ),
)

UPLIFT_CURVE = RecoverySequenceDomain(
    name="uplift_curve",
    description="从低落情绪恢复：先找到温暖安慰，再通过轻度活动和愉悦体验提振",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.COMFORT,
            emotion_target="找到温暖和安慰",
            scene_affinity={
                "quiet_cafe": 0.8, "park_bench": 0.5, "bookstore": 0.6,
                "river_walk": 0.4, "viewpoint": 0.3, "art_space": 0.4,
                "indie_shop": 0.4, "market": 0.2, "nature_trail": 0.5,
                "spa": 0.8, "community_space": 0.3, "open_square": 0.2,
            },
            duration_ratio=0.4,
            transition_signal="感觉被照顾了",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.RELEASE,
            emotion_target="通过轻度活动释放压抑感",
            scene_affinity={
                "quiet_cafe": 0.3, "park_bench": 0.6, "bookstore": 0.3,
                "river_walk": 0.8, "viewpoint": 0.7, "art_space": 0.5,
                "indie_shop": 0.4, "market": 0.4, "nature_trail": 0.8,
                "spa": 0.4, "community_space": 0.4, "open_square": 0.5,
            },
            duration_ratio=0.3,
            transition_signal="身体感觉舒展了",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.ENJOY,
            emotion_target="通过愉悦体验提振心情",
            scene_affinity={
                "quiet_cafe": 0.5, "park_bench": 0.3, "bookstore": 0.5,
                "river_walk": 0.5, "viewpoint": 0.6, "art_space": 0.7,
                "indie_shop": 0.6, "market": 0.6, "nature_trail": 0.4,
                "spa": 0.3, "community_space": 0.5, "open_square": 0.5,
            },
            duration_ratio=0.3,
            transition_signal="嘴角不自觉上扬",
        ),
    ),
)

CONNECTION_CURVE = RecoverySequenceDomain(
    name="connection_curve",
    description="从孤独感恢复：先找到舒适感，再通过轻度社交建立连接",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.COMFORT,
            emotion_target="在温暖环境中找到安全感",
            scene_affinity={
                "quiet_cafe": 0.8, "park_bench": 0.5, "bookstore": 0.6,
                "river_walk": 0.3, "viewpoint": 0.3, "art_space": 0.4,
                "indie_shop": 0.4, "market": 0.3, "nature_trail": 0.4,
                "spa": 0.7, "community_space": 0.5, "open_square": 0.3,
            },
            duration_ratio=0.3,
            transition_signal="不再感觉被排斥",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.INTERACT,
            emotion_target="在轻松环境中与人产生连接",
            scene_affinity={
                "quiet_cafe": 0.5, "park_bench": 0.3, "bookstore": 0.4,
                "river_walk": 0.4, "viewpoint": 0.4, "art_space": 0.6,
                "indie_shop": 0.5, "market": 0.7, "nature_trail": 0.3,
                "spa": 0.2, "community_space": 0.85, "open_square": 0.7,
            },
            duration_ratio=0.4,
            transition_signal="感觉不那么孤单",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.ENJOY,
            emotion_target="享受社交后的温暖感",
            scene_affinity={
                "quiet_cafe": 0.6, "park_bench": 0.4, "bookstore": 0.5,
                "river_walk": 0.5, "viewpoint": 0.5, "art_space": 0.5,
                "indie_shop": 0.5, "market": 0.5, "nature_trail": 0.4,
                "spa": 0.3, "community_space": 0.5, "open_square": 0.5,
            },
            duration_ratio=0.3,
            transition_signal="心情温暖，感觉被关心",
        ),
    ),
)

CELEBRATION_CURVE = RecoverySequenceDomain(
    name="celebration_curve",
    description="正向情绪延续：探索新事物，享受愉悦，品味当下",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.EXPLORE,
            emotion_target="延续好奇心和新鲜感",
            scene_affinity={
                "quiet_cafe": 0.3, "park_bench": 0.3, "bookstore": 0.5,
                "river_walk": 0.6, "viewpoint": 0.7, "art_space": 0.8,
                "indie_shop": 0.8, "market": 0.7, "nature_trail": 0.6,
                "spa": 0.2, "community_space": 0.5, "open_square": 0.6,
            },
            duration_ratio=0.3,
            transition_signal="发现了很多有趣的东西",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.ENJOY,
            emotion_target="享受当下的愉悦",
            scene_affinity={
                "quiet_cafe": 0.5, "park_bench": 0.4, "bookstore": 0.4,
                "river_walk": 0.6, "viewpoint": 0.7, "art_space": 0.6,
                "indie_shop": 0.5, "market": 0.6, "nature_trail": 0.5,
                "spa": 0.4, "community_space": 0.5, "open_square": 0.5,
            },
            duration_ratio=0.4,
            transition_signal="感觉这一天很值",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.RETURN,
            emotion_target="带着好心情回归",
            scene_affinity={
                "quiet_cafe": 0.6, "park_bench": 0.5, "bookstore": 0.5,
                "river_walk": 0.5, "viewpoint": 0.6, "art_space": 0.4,
                "indie_shop": 0.4, "market": 0.3, "nature_trail": 0.4,
                "spa": 0.3, "community_space": 0.4, "open_square": 0.5,
            },
            duration_ratio=0.3,
            transition_signal="心情很好，期待明天",
        ),
    ),
)

SAVOR_CURVE = RecoverySequenceDomain(
    name="savor_curve",
    description="正向平静延续：在安静中品味，在自然中沉浸，在美好中享受",
    phases=(
        PhaseConstraint(
            phase=RecoveryPhase.REST,
            emotion_target="延续内心的平静",
            scene_affinity={
                "quiet_cafe": 0.8, "park_bench": 0.7, "bookstore": 0.6,
                "river_walk": 0.5, "viewpoint": 0.5, "art_space": 0.3,
                "indie_shop": 0.2, "market": 0.1, "nature_trail": 0.6,
                "spa": 0.9, "community_space": 0.1, "open_square": 0.2,
            },
            duration_ratio=0.4,
            transition_signal="内心安宁",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.CALM,
            emotion_target="在自然中沉浸",
            scene_affinity={
                "quiet_cafe": 0.5, "park_bench": 0.9, "bookstore": 0.4,
                "river_walk": 0.8, "viewpoint": 0.8, "art_space": 0.4,
                "indie_shop": 0.3, "market": 0.1, "nature_trail": 0.9,
                "spa": 0.7, "community_space": 0.1, "open_square": 0.3,
            },
            duration_ratio=0.4,
            transition_signal="感觉与自然融为一体",
        ),
        PhaseConstraint(
            phase=RecoveryPhase.ENJOY,
            emotion_target="品味当下的美好",
            scene_affinity={
                "quiet_cafe": 0.7, "park_bench": 0.5, "bookstore": 0.5,
                "river_walk": 0.5, "viewpoint": 0.7, "art_space": 0.5,
                "indie_shop": 0.5, "market": 0.3, "nature_trail": 0.4,
                "spa": 0.3, "community_space": 0.3, "open_square": 0.4,
            },
            duration_ratio=0.2,
            transition_signal="感恩这一刻",
        ),
    ),
)

# ---------------------------------------------------------------------------
# Emotion tag -> recovery curve mapping
# ---------------------------------------------------------------------------

_EMOTION_CURVE_MAP: dict[str, RecoverySequenceDomain] = {
    "stress": STRESS_RECOVERY,
    "pressure": STRESS_RECOVERY,
    "fatigue": ENERGY_RECOVERY,
    "tired": ENERGY_RECOVERY,
    "exhausted": ENERGY_RECOVERY,
    "anxiety": CALM_RECOVERY,
    "overwhelmed": CALM_RECOVERY,
    "boredom": STIMULATION_CURVE,
    "restless": STIMULATION_CURVE,
    "bored": STIMULATION_CURVE,
    "low_mood": UPLIFT_CURVE,
    "sadness": UPLIFT_CURVE,
    "lonely": CONNECTION_CURVE,
    "happy": CELEBRATION_CURVE,
    "excited": CELEBRATION_CURVE,
    "peaceful": SAVOR_CURVE,
}

FALLBACK_CURVE = SAVOR_CURVE


def get_recovery_curve(emotion: str) -> RecoverySequenceDomain:
    """Look up recovery curve by emotion tag. Returns fallback for unknowns."""
    return _EMOTION_CURVE_MAP.get(emotion.lower(), FALLBACK_CURVE)


def get_recovery_phases(emotion: str) -> list[str]:
    """Get ordered phase names for an emotion tag. Convenience wrapper."""
    curve = get_recovery_curve(emotion)
    return [p.phase.value for p in curve.phases]
