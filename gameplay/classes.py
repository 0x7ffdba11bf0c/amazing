"""Playable class definitions and their initial run loadouts."""

from dataclasses import dataclass
from pathlib import Path

from content.registry import ContentValidationError, load_json_registry
from gameplay.affinities import get_affinity


@dataclass(frozen=True)
class CharacterClass:
    key: str
    name: str
    description: str
    max_health: int
    armor: int
    armor_name: str
    weapon_damage: int
    weapon_name: str
    potions: int
    bombs: int
    affinity: str = "neutral"


DEFAULT_CLASS_ID = "sentinelle"
CLASS_FIELDS = (
    "key", "name", "description", "max_health", "armor",
    "armor_name", "weapon_damage", "weapon_name", "potions",
    "bombs", "unlockable",
)
CLASS_TYPES = {
    "key": str,
    "name": str,
    "description": str,
    "max_health": int,
    "armor": int,
    "armor_name": str,
    "weapon_damage": int,
    "weapon_name": str,
    "potions": int,
    "bombs": int,
    "unlockable": bool,
}
CLASS_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "classes.json",
    CLASS_FIELDS,
    field_types=CLASS_TYPES,
)
ALL_CLASSES = tuple(
    CharacterClass(
        key=str(definition["key"]),
        name=str(definition["name"]),
        description=str(definition["description"]),
        max_health=int(definition["max_health"]),
        armor=int(definition["armor"]),
        armor_name=str(definition["armor_name"]),
        weapon_damage=int(definition["weapon_damage"]),
        weapon_name=str(definition["weapon_name"]),
        potions=int(definition["potions"]),
        bombs=int(definition["bombs"]),
        affinity=str(definition.get("affinity", "neutral")),
    )
    for definition in CLASS_DATA
)
PLAYABLE_CLASSES = tuple(
    character_class
    for character_class, definition in zip(ALL_CLASSES, CLASS_DATA)
    if not definition["unlockable"]
)
UNLOCKABLE_CLASSES = tuple(
    character_class
    for character_class, definition in zip(ALL_CLASSES, CLASS_DATA)
    if definition["unlockable"]
)
for character_class in ALL_CLASSES:
    get_affinity(character_class.affinity)
    if (character_class.max_health < 1
            or character_class.armor < 0
            or character_class.weapon_damage < 0
            or character_class.potions < 0
            or character_class.bombs < 0):
        raise ContentValidationError(
            f"Invalid character class: {character_class.key}"
        )
CLASS_BY_ID = {
    character_class.key: character_class
    for character_class in PLAYABLE_CLASSES + UNLOCKABLE_CLASSES
}


def get_character_class(class_id: str) -> CharacterClass:
    """Return one of the supported classes or reject an unknown save value."""
    try:
        return CLASS_BY_ID[class_id]
    except KeyError as error:
        raise ValueError(f"Unknown character class: {class_id}") from error
