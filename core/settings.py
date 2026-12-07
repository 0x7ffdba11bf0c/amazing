"""Validated application preference helpers."""

from typing import Any

from audio.settings import DEFAULT_AUDIO_SETTINGS, normalize_audio_settings


DEFAULT_APP_SETTINGS: dict[str, Any] = {
    "high_contrast": False,
    "autosave_mode": "actions",
    **DEFAULT_AUDIO_SETTINGS,
}


def normalize_app_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Normalize visual, autosave and audio preferences safely."""
    if not isinstance(settings, dict):
        raise ValueError("Application settings must be a JSON object")

    normalized = dict(DEFAULT_APP_SETTINGS)
    contrast = settings.get(
        "high_contrast", DEFAULT_APP_SETTINGS["high_contrast"]
    )
    if isinstance(contrast, bool):
        normalized["high_contrast"] = contrast

    autosave_mode = settings.get(
        "autosave_mode", DEFAULT_APP_SETTINGS["autosave_mode"]
    )
    if autosave_mode in ("actions", "floor"):
        normalized["autosave_mode"] = autosave_mode
    try:
        normalized.update(normalize_audio_settings(settings))
    except ValueError:
        normalized.update(DEFAULT_AUDIO_SETTINGS)
    return normalized


def app_settings_payload(settings: dict[str, Any]) -> dict[str, Any]:
    """Return only persisted preference fields from application state."""
    normalized = normalize_app_settings(settings)
    return {
        "high_contrast": normalized["high_contrast"],
        "autosave_mode": normalized["autosave_mode"],
        "audio_enabled": normalized["audio_enabled"],
        "music_volume": normalized["music_volume"],
        "effects_volume": normalized["effects_volume"],
        "music_track": normalized["music_track"],
    }
