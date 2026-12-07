"""Application persistence services and user data locations."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Optional
from core.settings import (
    DEFAULT_APP_SETTINGS,
    app_settings_payload,
    normalize_app_settings,
)
from progression.meta_progression import META_DEFAULTS, validate_meta_progress
from save_manager import (
    SaveStoreError,
    clear_save,
    load_history_record,
    load_meta_progress_record,
    load_profile_record,
    load_save,
    load_preferences,
    restore_run_payload,
    save_path_for_slot,
    write_history_record,
    write_meta_progress_record,
    write_profile_record,
    write_preferences,
    write_save,
)

PROFILE_PATH = Path.home() / ".a_maze_ing_profile.json"
META_PROFILE_PATH = Path.home() / ".a_maze_ing_meta.json"
RUN_HISTORY_PATH = Path.home() / ".a_maze_ing_history.json"
RUN_SAVE_PATH = Path.home() / ".a_maze_ing_run.json"
SETTINGS_PATH = Path.home() / ".a_maze_ing_settings.json"


def load_profile() -> dict[str, int]:
    """Load local records and report unreadable profile files."""
    defaults = {"best_score": 0, "best_floor": 0}
    try:
        return load_profile_record(PROFILE_PATH)
    except (OSError, SaveStoreError, ValueError, TypeError) as error:
        print(f"Could not read game profile: {error}", file=sys.stderr)
    return defaults


def save_profile(profile: dict[str, int]) -> None:
    """Persist local arcade records and report write failures."""
    try:
        write_profile_record(PROFILE_PATH, profile)
    except (OSError, SaveStoreError) as error:
        print(f"Could not save game profile: {error}", file=sys.stderr)


def update_profile(profile: dict[str, int], score: int, floor: int) -> None:
    """Keep the best score and deepest reached floor."""
    profile["best_score"] = max(profile["best_score"], score)
    profile["best_floor"] = max(profile["best_floor"], floor)


def load_meta_progress() -> dict[str, Any]:
    """Load permanent upgrades and achievements, reporting storage failures."""
    try:
        return load_meta_progress_record(META_PROFILE_PATH)
    except (OSError, SaveStoreError, ValueError, TypeError) as error:
        print(f"Could not read permanent progression: {error}",
              file=sys.stderr)
    return validate_meta_progress(META_DEFAULTS)


def save_meta_progress(meta: dict[str, Any]) -> bool:
    """Persist permanent progress and report failures."""
    try:
        write_meta_progress_record(META_PROFILE_PATH, meta)
    except (OSError, SaveStoreError, ValueError, TypeError) as error:
        print(f"Could not save permanent progression: {error}",
              file=sys.stderr)
        return False
    return True


def load_app_settings() -> dict[str, Any]:
    """Load validated persistent preferences with safe defaults."""
    settings = dict(DEFAULT_APP_SETTINGS)
    try:
        saved = load_preferences(SETTINGS_PATH)
    except (OSError, SaveStoreError) as error:
        print(f"Could not read game settings: {error}", file=sys.stderr)
        return settings
    if saved is None:
        return settings

    try:
        settings = normalize_app_settings(saved)
    except ValueError as error:
        print(f"Invalid application settings; using defaults: {error}",
              file=sys.stderr)
    return settings


def save_app_settings(settings: dict[str, Any]) -> None:
    """Persist the supported preferences without unrelated run state."""
    try:
        payload = app_settings_payload(settings)
        write_preferences(SETTINGS_PATH, payload)
    except (OSError, SaveStoreError, ValueError) as error:
        print(f"Could not save game settings: {error}", file=sys.stderr)


def should_autosave_checkpoint(
        settings: dict[str, Any], checkpoint_dirty: bool) -> bool:
    """Save each changed checkpoint only in frequent autosave mode."""
    return checkpoint_dirty and settings.get("autosave_mode") == "actions"


def save_run_history(event_log: list[str]) -> None:
    """Persist the most recent run journal for the main-menu archive."""
    try:
        write_history_record(RUN_HISTORY_PATH, event_log)
    except (OSError, SaveStoreError) as error:
        print(f"Could not save run journal: {error}", file=sys.stderr)


def load_run_history() -> list[str]:
    """Load the last run journal, reporting damaged or unreadable files."""
    try:
        return load_history_record(RUN_HISTORY_PATH)
    except (OSError, SaveStoreError, ValueError, TypeError) as error:
        print(f"Could not read run journal: {error}", file=sys.stderr)
        return []


def save_active_run(snapshot: dict[str, Any], slot: int = 1) -> None:
    """Persist a versioned checkpoint and retain its last good copy."""
    try:
        write_save(save_path_for_slot(RUN_SAVE_PATH, slot), snapshot)
    except (OSError, SaveStoreError) as error:
        print(f"Could not save active run: {error}", file=sys.stderr)


def clear_active_run(slot: int = 1) -> None:
    """Remove a completed or intentionally replaced run checkpoint."""
    try:
        clear_save(save_path_for_slot(RUN_SAVE_PATH, slot))
    except OSError as error:
        print(f"Could not remove active run: {error}", file=sys.stderr)


def restore_active_run(slot: int = 1) -> Optional[dict[str, Any]]:
    """Load and validate a checkpoint, rejecting malformed run data."""
    try:
        loaded = load_save(save_path_for_slot(RUN_SAVE_PATH, slot))
        if loaded is None:
            return None
        restored = restore_run_payload(loaded.payload)
        if loaded.recovered_from_backup:
            print("Recovered active run from its backup.", file=sys.stderr)
        if loaded.migrated or loaded.recovered_from_backup:
            save_active_run(loaded.payload, slot)
        return restored
    except FileNotFoundError:
        return None
    except (OSError, SaveStoreError, ValueError, TypeError, IndexError) \
            as error:
        print(f"Could not restore active run: {error}", file=sys.stderr)
        return None
