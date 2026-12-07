"""Floor-scaled equipment rarity tiers."""

import random
from dataclasses import dataclass
from pathlib import Path

from content.registry import ContentValidationError, load_json_registry


@dataclass(frozen=True)
class Rarity:
    key: str
    label: str
    power: int
    accent: str


RARITY_FIELDS = ("key", "label", "power", "accent")
RARITY_TYPES = {
    "key": str,
    "label": str,
    "power": int,
    "accent": str,
}
RARITY_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "rarities.json",
    RARITY_FIELDS,
    field_types=RARITY_TYPES,
)
RARITY_LIST = tuple(
    Rarity(
        str(definition["key"]),
        str(definition["label"]),
        int(definition["power"]),
        str(definition["accent"]),
    )
    for definition in RARITY_DATA
)
for rarity in RARITY_LIST:
    if rarity.power < 1 or not rarity.label or not rarity.accent:
        raise ContentValidationError(
            f"Invalid rarity definition: {rarity.key}"
        )
RARITIES = {rarity.key: rarity for rarity in RARITY_LIST}
if not {"common", "rare", "epic"} <= set(RARITIES):
    raise ContentValidationError(
        "Rarity content must define common, rare and epic"
    )
COMMON = RARITIES["common"]
RARE = RARITIES["rare"]
EPIC = RARITIES["epic"]


def roll_rarity(rng: random.Random, floor: int) -> Rarity:
    """Return a rarity unlocked by floor, with later epic variation."""
    if type(floor) is not int or floor < 1:
        raise ValueError("Loot floor must be a positive integer")
    if floor < 4:
        return COMMON
    if floor < 7:
        return RARE
    epic_chance = min(0.8, 0.35 + (floor - 7) * 0.1)
    return EPIC if rng.random() < epic_chance else RARE
