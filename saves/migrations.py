"""Validation-neutral migrations for legacy A-Maze-ing save payloads."""

import random
from typing import Any

from gameplay.classes import DEFAULT_CLASS_ID


def migrate_legacy_run_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Upgrade an unversioned run checkpoint without dropping fields."""
    payload = dict(data)
    payload.setdefault("armor", 0)
    payload.setdefault("armor_name", "AUCUNE")
    payload.setdefault("weapon_damage", 0)
    payload.setdefault("weapon_name", "AUCUNE")
    payload.setdefault("character_class", DEFAULT_CLASS_ID)
    payload.setdefault("character_level", 1)
    payload.setdefault("experience", 0)
    payload.setdefault("skill_points", 0)
    payload.setdefault("skill_ranks", {})
    payload.setdefault("upgrade_ranks", {})
    payload.setdefault("unlocked_synergies", [])
    payload.setdefault("pending_levelups", 0)
    payload.setdefault("pending_upgrade_offers", [])
    payload.setdefault("cleared_features", [])
    return payload


def restore_random_state(value: Any) -> Any:
    """Convert JSON arrays back to the tuple shape used by Random."""
    if isinstance(value, list):
        return tuple(restore_random_state(item) for item in value)
    return value


def restored_random(value: Any) -> random.Random:
    """Create a random generator with a deserialized state."""
    rng = random.Random()
    rng.setstate(restore_random_state(value))
    return rng
