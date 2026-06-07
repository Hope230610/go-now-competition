"""Response caching for LLM judge evaluations.

Ensures deterministic replay by caching judge responses by content hash.
"""

import hashlib
from dataclasses import dataclass, field

from .llm_judge import JudgeScore


class JudgeCache:
    """Content-hash-based cache for judge evaluation responses.

    Ensures that the same recommendation text always produces the same
    judge scores across test runs.
    """

    def __init__(self):
        self._store: dict[str, JudgeScore] = {}

    def _key(self, text: str, emotion_state: str = "") -> str:
        return hashlib.sha256(f"{text}||{emotion_state}".encode()).hexdigest()

    def get(self, text: str, emotion_state: str = "") -> JudgeScore | None:
        return self._store.get(self._key(text, emotion_state))

    def put(self, text: str, score: JudgeScore, emotion_state: str = ""):
        self._store[self._key(text, emotion_state)] = score

    def has(self, text: str, emotion_state: str = "") -> bool:
        return self._key(text, emotion_state) in self._store

    def preload(self, entries: list[tuple[str, JudgeScore, str]]):
        """Preload cache with known (text, score, emotion_state) tuples."""
        for text, score, emotion_state in entries:
            self.put(text, score, emotion_state)

    def clear(self):
        self._store.clear()

    @property
    def size(self) -> int:
        return len(self._store)


# Global cache instance for test sessions
_global_cache = JudgeCache()


def get_global_cache() -> JudgeCache:
    return _global_cache
