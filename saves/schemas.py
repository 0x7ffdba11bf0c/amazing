"""Persistence schemas and envelope constants for A-Maze-ing records."""

from dataclasses import dataclass
from typing import Any


CURRENT_SCHEMA_VERSION = 1
SAVE_SLOT_COUNT = 3

RUN_FORMAT = "a-maze-ing-run"
SETTINGS_FORMAT = "a-maze-ing-settings"
PROFILE_FORMAT = "a-maze-ing-profile"
META_FORMAT = "a-maze-ing-meta"
HISTORY_FORMAT = "a-maze-ing-history"


class SaveStoreError(ValueError):
    """Raised when no valid save can be read or encoded."""


@dataclass(frozen=True)
class LoadedRecord:
    payload: dict[str, Any]
    migrated: bool = False
    recovered_from_backup: bool = False
