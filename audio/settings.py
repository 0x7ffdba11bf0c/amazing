"""Validated independent settings for procedural game audio."""

from pathlib import Path
from typing import Any


DEFAULT_AUDIO_SETTINGS: dict[str, Any] = {
    "audio_enabled": True,
    "music_volume": 0.35,
    "effects_volume": 0.7,
    "music_track": "",
}


def normalize_audio_settings(
        settings: dict[str, Any]) -> dict[str, Any]:
    """Validate persisted audio preferences and fill fields from defaults."""
    normalized: dict[str, Any] = {}
    enabled = settings.get(
        "audio_enabled", DEFAULT_AUDIO_SETTINGS["audio_enabled"]
    )
    if not isinstance(enabled, bool):
        raise ValueError("audio_enabled must be a boolean")
    normalized["audio_enabled"] = enabled

    music_track = settings.get(
        "music_track", DEFAULT_AUDIO_SETTINGS["music_track"]
    )
    if (not isinstance(music_track, str)
            or Path(music_track).name != music_track
            or "\\" in music_track
            or (music_track and not music_track.lower().endswith(".mp3"))):
        raise ValueError("music_track must be an MP3 file name")
    normalized["music_track"] = music_track

    for key in ("music_volume", "effects_volume"):
        volume = settings.get(key, DEFAULT_AUDIO_SETTINGS[key])
        if (isinstance(volume, bool)
                or not isinstance(volume, (int, float))
                or not 0 <= volume <= 1):
            raise ValueError(f"{key} must be between 0 and 1")
        normalized[key] = float(volume)
    return normalized
