"""Versioned, recoverable storage for active A-Maze-ing runs."""

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from gameplay.classes import DEFAULT_CLASS_ID, get_character_class
from gameplay.modes import MODES
from gameplay.progression import (
    MAX_CHARACTER_LEVEL,
    RARITY_MIN_LEVEL,
    SKILL_TREES,
    experience_to_next_level,
    validate_skill_ranks,
)
from gameplay.run_builds import (
    UPGRADES,
    build_effects,
    validate_synergies,
    validate_upgrade_ranks,
)
from inventory.inventory import BACKPACK_CAPACITY
from inventory.items import EquipmentItem
from progression.meta_progression import validate_meta_progress
from saves.manager import (
    atomic_write as _saves_atomic_write,
    atomic_write_bytes as _saves_atomic_write_bytes,
    backup_path,
    canonical_payload,
    encode_envelope,
    load_record as _saves_load_record,
    unused_corrupt_path,
    verified_payload,
    write_record as _saves_write_record,
)
from saves.migrations import (
    migrate_legacy_run_payload,
    restore_random_state,
)
from saves.schemas import (
    CURRENT_SCHEMA_VERSION,
    SAVE_SLOT_COUNT as _SAVE_SLOT_COUNT,
    SaveStoreError,
)

SAVE_SLOT_COUNT = _SAVE_SLOT_COUNT


def save_path_for_slot(base_path: Path, slot: int) -> Path:
    """Resolve a slot through the persistence package compatibility API."""
    from saves.manager import save_path_for_slot as resolve_save_path

    return resolve_save_path(base_path, slot)


@dataclass(frozen=True)
class LoadedRun:
    payload: dict[str, Any]
    migrated: bool = False
    recovered_from_backup: bool = False


@dataclass(frozen=True)
class LoadedRecord:
    payload: dict[str, Any]
    migrated: bool = False
    recovered_from_backup: bool = False


def has_save(path: Path) -> bool:
    """Return whether a primary save or its recovery copy exists."""
    return path.is_file() or backup_path(path).is_file()


def _canonical_payload(payload: dict[str, Any]) -> str:
    return canonical_payload(payload)


def _migrate_legacy_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Upgrade the original unversioned checkpoint without dropping fields."""
    return migrate_legacy_run_payload(data)


def _verified_payload(document: dict[str, Any],
                      expected_format: str) -> dict[str, Any]:
    return verified_payload(
        document, expected_format, CURRENT_SCHEMA_VERSION
    )


def _encode_envelope(format_name: str, payload: dict[str, Any]) -> str:
    return encode_envelope(
        format_name, payload, CURRENT_SCHEMA_VERSION
    )


def _decode_save(contents: str) -> LoadedRun:
    try:
        document = json.loads(contents)
    except (json.JSONDecodeError, TypeError) as error:
        raise SaveStoreError(f"Invalid save JSON: {error}") from error
    if not isinstance(document, dict):
        raise SaveStoreError("Run save must contain a JSON object")

    if "schema_version" not in document:
        return LoadedRun(_migrate_legacy_payload(document), migrated=True)

    return LoadedRun(_verified_payload(document, "a-maze-ing-run"))


def load_save(path: Path) -> Optional[LoadedRun]:
    """Load a primary save, falling back to its last verified copy."""
    candidates = (path, backup_path(path))
    failures: list[str] = []
    found = False
    for index, candidate in enumerate(candidates):
        try:
            contents = candidate.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except (OSError, UnicodeError) as error:
            found = True
            failures.append(f"{candidate.name}: {error}")
            continue

        found = True
        try:
            loaded = _decode_save(contents)
        except (SaveStoreError, UnicodeError) as error:
            failures.append(f"{candidate.name}: {error}")
            continue
        return LoadedRun(
            loaded.payload,
            migrated=loaded.migrated,
            recovered_from_backup=index == 1,
        )

    if not found:
        return None
    details = "; ".join(failures)
    raise SaveStoreError(f"No valid run save or backup was found: {details}")


def _cell_from_data(value: Any, width: int, height: int) -> tuple[int, int]:
    """Validate a serialized maze coordinate."""
    if (not isinstance(value, list) or len(value) != 2
            or not all(isinstance(coord, int) for coord in value)):
        raise ValueError("active run contains an invalid encounter position")
    point = (value[0], value[1])
    if not (0 <= point[0] < width and 0 <= point[1] < height):
        raise ValueError("active run encounter is outside the maze")
    return point


def _restore_random_state(value: Any) -> Any:
    """Convert JSON arrays back to the nested tuple used by random.Random."""
    return restore_random_state(value)


def restore_run_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and reconstruct a serialized active run without file I/O."""
    grid_data = data.get("grid")
    if (not isinstance(grid_data, list) or not grid_data
            or not all(
                isinstance(row, list) and row for row in grid_data
            )):
        raise ValueError("active run contains an invalid maze grid")
    if not all(
            isinstance(value, int) for row in grid_data for value in row):
        raise ValueError("active run maze cells must be integers")
    maze_width = len(grid_data[0])
    if any(len(row) != maze_width for row in grid_data):
        raise ValueError("active run maze rows have different widths")

    def cell(name: str) -> tuple[int, int]:
        value = data.get(name)
        if (not isinstance(value, list) or len(value) != 2
                or not all(isinstance(coord, int) for coord in value)):
            raise ValueError(f"active run has an invalid {name}")
        point = (value[0], value[1])
        if not (0 <= point[0] < maze_width
                and 0 <= point[1] < len(grid_data)):
            raise ValueError(f"active run {name} is outside the maze")
        return point

    entry = cell("entry")
    exit_ = cell("exit")
    position = cell("position")
    discovered_data = data.get("discovered")
    if not isinstance(discovered_data, list):
        raise ValueError("active run discovery map is invalid")
    discovered = {
        _cell_from_data(point, maze_width, len(grid_data))
        for point in discovered_data
    }
    monsters_data = data.get("monsters")
    treasures_data = data.get("treasures")
    if not isinstance(monsters_data, list) or not isinstance(
            treasures_data, list):
        raise ValueError("active run encounters are invalid")
    monsters = [_cell_from_data(point, maze_width, len(grid_data))
                for point in monsters_data]
    monster_sprite_origins: dict[
        tuple[int, int], tuple[int, int]
    ]
    sprite_origins_data = data.get("monster_sprite_origins")
    if sprite_origins_data is None:
        monster_sprite_origins = {
            point: point for point in set(monsters)
        }
    else:
        if not isinstance(sprite_origins_data, list):
            raise ValueError(
                "active run monster sprite identities are invalid"
            )
        monster_sprite_origins = {}
        for item in sprite_origins_data:
            if not isinstance(item, list) or len(item) != 2:
                raise ValueError(
                    "active run monster sprite identities are invalid"
                )
            point = _cell_from_data(item[0], maze_width, len(grid_data))
            origin = _cell_from_data(item[1], maze_width, len(grid_data))
            if point in monster_sprite_origins:
                raise ValueError(
                    "active run monster sprite identities are duplicated"
                )
            monster_sprite_origins[point] = origin
        if (set(monster_sprite_origins) != set(monsters)
                or len(monster_sprite_origins) != len(monsters)
                or len(set(monster_sprite_origins.values()))
                != len(monster_sprite_origins)):
            raise ValueError(
                "active run monster sprite identities are inconsistent"
            )
    treasures = [_cell_from_data(point, maze_width, len(grid_data))
                 for point in treasures_data]
    log = data.get("event_log")
    if (not isinstance(log, list)
            or not all(isinstance(entry, str) for entry in log)):
        raise ValueError("active run journal is invalid")
    cleared_features = data.get("cleared_features", [])
    if (not isinstance(cleared_features, list)
            or not all(isinstance(feature, str)
                       for feature in cleared_features)):
        raise ValueError("active run dungeon features are invalid")
    mode = data.get("mode")
    if not isinstance(mode, str) or mode not in MODES:
        raise ValueError("active run mode is invalid")
    numeric_fields = (
        "seed", "level", "health", "max_health", "potions",
        "bombs", "credits", "score", "elapsed_seconds"
    )
    if not all(isinstance(data.get(key), int) for key in numeric_fields):
        raise ValueError("active run contains invalid numeric values")
    if (data["level"] < 1 or data["max_health"] < 1
            or not 0 <= data["health"] <= data["max_health"]
            or min(data["potions"], data["bombs"], data["credits"],
                   data["score"], data["elapsed_seconds"]) < 0):
        raise ValueError("active run level or health is invalid")
    floor_base_size = data.get(
        "floor_base_size", max(20, len(grid_data), maze_width)
    )
    if type(floor_base_size) is not int or floor_base_size < 20:
        raise ValueError("active run base maze size is invalid")
    armor = data.get("armor", 0)
    weapon_damage = data.get("weapon_damage", 0)
    armor_name = data.get("armor_name", "AUCUNE")
    weapon_name = data.get("weapon_name", "AUCUNE")
    if (type(armor) is not int or armor < 0
            or not isinstance(weapon_damage, int)
            or not 0 <= weapon_damage <= 3
            or not isinstance(armor_name, str)
            or not isinstance(weapon_name, str)):
        raise ValueError("active run equipment is invalid")
    backpack_items: list[EquipmentItem] = []
    inventory_data = data.get("inventory")
    if inventory_data is not None:
        if not isinstance(inventory_data, dict):
            raise ValueError("active run inventory is invalid")
        for key in ("potions", "bombs", "credits"):
            if (type(inventory_data.get(key)) is not int
                    or inventory_data[key] != data[key]):
                raise ValueError(
                    f"active run inventory {key} does not match run state"
                )
        equipment_data = inventory_data.get("equipment")
        if not isinstance(equipment_data, dict):
            raise ValueError("active run inventory equipment is invalid")
        for slot, name, value in (
                ("armor", armor_name, armor),
                ("weapon", weapon_name, weapon_damage)):
            item_data = equipment_data.get(slot)
            if (not isinstance(item_data, dict)
                    or item_data.get("name") != name
                    or type(item_data.get("value")) is not int
                    or item_data["value"] != value):
                raise ValueError(
                    f"active run {slot} slot does not match run state"
                )
        backpack_data = inventory_data.get("backpack")
        if (not isinstance(backpack_data, list)
                or len(backpack_data) > BACKPACK_CAPACITY):
            raise ValueError("active run backpack contents are invalid")
        for item_data in backpack_data:
            if not isinstance(item_data, dict):
                raise ValueError("Backpack equipment data is invalid")
            backpack_items.append(EquipmentItem.from_payload(item_data))
    if not isinstance(data.get("high_contrast"), bool):
        raise ValueError("active run contrast setting is invalid")
    character_class = data.get("character_class", DEFAULT_CLASS_ID)
    if not isinstance(character_class, str):
        raise ValueError("active run character class is invalid")
    get_character_class(character_class)
    character_level = data.get("character_level", 1)
    experience = data.get("experience", 0)
    skill_points = data.get("skill_points", 0)
    if (type(character_level) is not int
            or not 1 <= character_level <= MAX_CHARACTER_LEVEL
            or type(experience) is not int or experience < 0
            or experience >= experience_to_next_level(character_level)
            or type(skill_points) is not int or skill_points < 0):
        raise ValueError("active run character progression is invalid")
    skill_ranks = data.get("skill_ranks", {})
    if not isinstance(skill_ranks, dict):
        raise ValueError("active run skill ranks are invalid")
    validate_skill_ranks(
        character_class, skill_ranks, character_level, skill_points
    )
    upgrade_ranks = validate_upgrade_ranks(
        data.get("upgrade_ranks", {})
    )
    unlocked_synergies = data.get("unlocked_synergies", [])
    validate_synergies(upgrade_ranks, unlocked_synergies)
    armor_bonus = int(
        build_effects(upgrade_ranks, unlocked_synergies).get("armor", 0)
    )
    armor_bonus += sum(
        skill.amount for skill in SKILL_TREES[character_class]
        if skill.stat == "armor" and skill_ranks.get(skill.key) == 1
    )
    equipment_armor = data.get("equipment_armor")
    if equipment_armor is None:
        equipment_armor = max(0, armor - armor_bonus)
        armor = equipment_armor + armor_bonus
    elif (type(equipment_armor) is not int
            or not 0 <= equipment_armor <= 3
            or armor != equipment_armor + armor_bonus):
        raise ValueError("active run armor does not match its bonuses")
    if inventory_data is not None:
        armor_slot = inventory_data["equipment"]["armor"]
        base_value = armor_slot.get("base_value")
        if ("equipment_armor" in data
                and (type(base_value) is not int
                     or base_value != equipment_armor)):
            raise ValueError("active run armor base value is inconsistent")
    pending_levelups = data.get("pending_levelups", 0)
    pending_offers = data.get("pending_upgrade_offers", [])
    if (type(pending_levelups) is not int or pending_levelups < 0
            or pending_levelups > character_level - 1
            or not isinstance(pending_offers, list)
            or len(pending_offers) > 3
            or any(not isinstance(key, str) for key in pending_offers)
            or len(set(pending_offers)) != len(pending_offers)
            or any(
                not isinstance(key, str)
                or key not in UPGRADES
                or character_level < UPGRADES[key].minimum_level
                or character_level
                < RARITY_MIN_LEVEL[UPGRADES[key].rarity]
                or upgrade_ranks.get(key, 0)
                >= UPGRADES[key].maximum_rank
                for key in pending_offers
            )
            or (pending_offers and pending_levelups == 0)
            or (pending_offers and len(pending_offers) != 3)):
        raise ValueError("Active run pending level-up choices are invalid")
    rng = random.Random()
    rng.setstate(_restore_random_state(data.get("rng_state")))
    return {
        "grid": grid_data,
        "entry": entry,
        "exit": exit_,
        "position": position,
        "monsters": monsters,
        "monster_sprite_origins": monster_sprite_origins,
        "treasures": treasures,
        "discovered": discovered,
        "event_log": log[-8:],
        "cleared_features": sorted(set(cleared_features)),
        "floor_base_size": floor_base_size,
        "rng": rng,
        **{key: data[key] for key in numeric_fields},
        "armor": armor,
        "equipment_armor": equipment_armor,
        "weapon_damage": weapon_damage,
        "armor_name": armor_name,
        "weapon_name": weapon_name,
        "backpack_items": backpack_items,
        "character_class": character_class,
        "character_level": character_level,
        "experience": experience,
        "skill_points": skill_points,
        "skill_ranks": skill_ranks,
        "upgrade_ranks": upgrade_ranks,
        "unlocked_synergies": unlocked_synergies,
        "pending_levelups": pending_levelups,
        "pending_upgrade_offers": pending_offers,
        "mode": data["mode"],
        "high_contrast": data["high_contrast"],
    }


def _decode_record(
        contents: str, format_name: str, allow_legacy_object: bool,
        legacy_list_key: Optional[str]) -> LoadedRecord:
    try:
        document = json.loads(contents)
    except (json.JSONDecodeError, TypeError) as error:
        raise SaveStoreError(f"Invalid {format_name} JSON: {error}") from error

    if isinstance(document, dict) and "schema_version" not in document:
        if not allow_legacy_object:
            raise SaveStoreError(f"Unversioned {format_name} is not supported")
        return LoadedRecord(document, migrated=True)
    if isinstance(document, list) and legacy_list_key is not None:
        return LoadedRecord({legacy_list_key: document}, migrated=True)
    if not isinstance(document, dict):
        raise SaveStoreError(f"{format_name} must contain a JSON object")
    return LoadedRecord(_verified_payload(document, format_name))


def load_record(
        path: Path, format_name: str, allow_legacy_object: bool = False,
        legacy_list_key: Optional[str] = None) -> Optional[LoadedRecord]:
    """Load a versioned record, migrate its legacy form, or recover backup."""
    loaded = _saves_load_record(
        path, format_name, allow_legacy_object,
        legacy_list_key, CURRENT_SCHEMA_VERSION
    )
    if loaded is None:
        return None
    return LoadedRecord(
        loaded.payload,
        migrated=loaded.migrated,
        recovered_from_backup=loaded.recovered_from_backup,
    )


def _preserve_previous_record(
        path: Path, format_name: str, allow_legacy_object: bool,
        legacy_list_key: Optional[str]) -> None:
    try:
        contents = path.read_bytes()
    except FileNotFoundError:
        return
    try:
        _decode_record(
            contents.decode("utf-8"), format_name,
            allow_legacy_object, legacy_list_key
        )
    except (SaveStoreError, UnicodeError):
        _atomic_write_bytes(_unused_corrupt_path(path), contents)
        return
    _atomic_write_bytes(backup_path(path), contents)


def write_record(
        path: Path, format_name: str, payload: dict[str, Any],
        allow_legacy_object: bool = False,
        legacy_list_key: Optional[str] = None) -> None:
    """Atomically store a checksummed record and keep its last valid copy."""
    _saves_write_record(
        path, format_name, payload,
        allow_legacy_object, legacy_list_key,
        CURRENT_SCHEMA_VERSION,
        _atomic_write,
        _atomic_write_bytes,
    )


def load_preferences(path: Path) -> Optional[dict[str, Any]]:
    """Load checksummed application preferences, recovering if needed."""
    loaded = load_record(path, "a-maze-ing-settings")
    if loaded is None:
        return None
    if loaded.recovered_from_backup:
        write_preferences(path, loaded.payload)
    return loaded.payload


def _atomic_write_bytes(path: Path, contents: bytes) -> None:
    _saves_atomic_write_bytes(path, contents)


def _atomic_write(path: Path, contents: str) -> None:
    _saves_atomic_write(path, contents)


def _unused_corrupt_path(path: Path) -> Path:
    return unused_corrupt_path(path)


def _preserve_previous_save(path: Path) -> None:
    try:
        contents = path.read_bytes()
    except FileNotFoundError:
        return

    try:
        _decode_save(contents.decode("utf-8"))
    except (SaveStoreError, UnicodeError):
        corrupt_copy = _unused_corrupt_path(path)
        _atomic_write_bytes(corrupt_copy, contents)
        return
    _atomic_write_bytes(backup_path(path), contents)


def write_save(path: Path, payload: dict[str, Any]) -> None:
    """Write a checksummed save atomically, retaining a recovery copy."""
    contents = _encode_envelope("a-maze-ing-run", payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    _preserve_previous_save(path)
    _atomic_write(path, contents)


def write_preferences(path: Path, payload: dict[str, Any]) -> None:
    """Persist application preferences with an atomic versioned envelope."""
    write_record(path, "a-maze-ing-settings", payload)


def load_profile_record(path: Path) -> dict[str, int]:
    """Load and migrate the arcade profile, recovering the last good record."""
    profile = {"best_score": 0, "best_floor": 0}
    loaded = load_record(
        path, "a-maze-ing-profile", allow_legacy_object=True
    )
    if loaded is None:
        return profile

    for key in profile:
        value = loaded.payload.get(key, 0)
        if type(value) is not int or value < 0:
            raise ValueError(f"profile field {key} must be a positive integer")
        profile[key] = value
    if loaded.migrated or loaded.recovered_from_backup:
        write_profile_record(path, profile)
    return profile


def write_profile_record(path: Path, profile: dict[str, int]) -> None:
    """Persist the supported local arcade-record fields."""
    write_record(
        path, "a-maze-ing-profile", profile, allow_legacy_object=True
    )


def load_meta_progress_record(path: Path) -> dict[str, Any]:
    """Load and validate permanent progression, migrating older records."""
    loaded = load_record(
        path, "a-maze-ing-meta", allow_legacy_object=True
    )
    if loaded is None:
        return validate_meta_progress({})
    meta = validate_meta_progress(loaded.payload)
    if loaded.migrated or loaded.recovered_from_backup:
        write_meta_progress_record(path, meta)
    return meta


def write_meta_progress_record(
        path: Path, meta: dict[str, Any]) -> None:
    """Persist validated permanent progression in its own versioned record."""
    write_record(
        path, "a-maze-ing-meta", validate_meta_progress(meta),
        allow_legacy_object=True
    )


def load_history_record(path: Path) -> list[str]:
    """Load and migrate the recent event journal."""
    loaded = load_record(
        path, "a-maze-ing-history", legacy_list_key="entries"
    )
    if loaded is None:
        return []
    entries = loaded.payload.get("entries")
    if not isinstance(entries, list) or not all(
            isinstance(entry, str) for entry in entries):
        raise ValueError("run journal must contain a list of strings")
    recent_entries = entries[-8:]
    if loaded.migrated or loaded.recovered_from_backup:
        write_history_record(path, recent_entries)
    return recent_entries


def write_history_record(path: Path, entries: list[str]) -> None:
    """Persist the most recent eight journal events."""
    write_record(
        path, "a-maze-ing-history",
        {"entries": entries[-8:]}, legacy_list_key="entries"
    )


def clear_save(path: Path) -> None:
    """Remove a completed run and its recovery copy."""
    for candidate in (path, backup_path(path)):
        try:
            candidate.unlink()
        except FileNotFoundError:
            pass
