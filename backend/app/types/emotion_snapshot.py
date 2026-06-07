"""TypedDict definitions for JSONB columns — EmotionSnapshot."""

from typing import TypedDict


class EmotionRawInput(TypedDict, total=False):
    """Schema for EmotionSnapshot.raw_input JSONB field.

    Captures the original user input in its raw form.
    Structure varies by input_method (text / voice / emoji).
    """

    text: str
    voice_transcript: str
    emoji_combination: str
    language: str
    word_count: int
