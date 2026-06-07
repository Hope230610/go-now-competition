"""Input method enum — how the user provided their emotion input."""

import enum


class InputMethod(str, enum.Enum):
    """Identifies the input modality for emotion capture.

    MVP supports text; voice and emoji are planned for future phases.
    """

    TEXT = "text"
    VOICE = "voice"
    EMOJI = "emoji"
