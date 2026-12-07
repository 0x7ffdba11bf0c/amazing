"""Audio playback and persisted sound preferences."""

from audio.manager import AudioManager
from audio.settings import DEFAULT_AUDIO_SETTINGS, normalize_audio_settings

__all__ = [
    "AudioManager",
    "DEFAULT_AUDIO_SETTINGS",
    "normalize_audio_settings",
]
