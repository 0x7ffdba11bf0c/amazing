"""Data-driven monster families and rare encounter rolls."""

import random
from dataclasses import dataclass
from pathlib import Path

from content.registry import ContentValidationError, load_json_registry
from gameplay.affinities import affinity_for_biome, get_affinity


@dataclass(frozen=True)
class MonsterDefinition:
    key: str
    name: str
    biome: str
    minimum_floor: int
    minimum_health: int
    maximum_health: int
    experience: int
    credit_bonus: int = 0
    rare: bool = False
    affinity: str = "neutral"

    def roll_health(self, rng: random.Random, floor: int) -> int:
        """Scale health gently while preserving the family baseline."""
        return rng.randint(
            self.minimum_health, self.maximum_health
        ) + min(8, floor // 2 + 1)


MONSTER_FIELDS = (
    "key", "name", "biome", "minimum_floor",
    "minimum_health", "maximum_health", "experience", "credit_bonus",
    "rare",
)
MONSTER_TYPES = {
    "key": str,
    "name": str,
    "biome": str,
    "minimum_floor": int,
    "minimum_health": int,
    "maximum_health": int,
    "experience": int,
    "credit_bonus": int,
    "rare": bool,
}
CONTENT_ROOT = Path(__file__).resolve().parents[1] / "content"
MONSTER_DATA = tuple(
    definition
    for filename in ("monsters.json", "glasswake_monsters.json")
    for definition in load_json_registry(
        CONTENT_ROOT / filename,
        MONSTER_FIELDS,
        field_types=MONSTER_TYPES,
    )
)
if len({definition["key"] for definition in MONSTER_DATA}) != len(
        MONSTER_DATA):
    raise ContentValidationError("Monster keys must be globally unique")
MONSTERS = tuple(
    MonsterDefinition(
        key=definition["key"],
        name=definition["name"],
        biome=definition["biome"],
        minimum_floor=definition["minimum_floor"],
        minimum_health=definition["minimum_health"],
        maximum_health=definition["maximum_health"],
        experience=definition["experience"],
        credit_bonus=definition["credit_bonus"],
        rare=definition["rare"],
        affinity=str(definition.get(
            "affinity", affinity_for_biome(str(definition["biome"]))
        )),
    )
    for definition in MONSTER_DATA
)
for monster in MONSTERS:
    get_affinity(monster.affinity)
    if (monster.minimum_floor < 1
            or monster.minimum_health < 1
            or monster.maximum_health < monster.minimum_health
            or monster.experience < 1
            or monster.credit_bonus < 0
            or not monster.name
            or not monster.biome):
        raise ContentValidationError(
            f"Invalid monster definition: {monster.key}"
        )


def monster_for_encounter(
        rng: random.Random, biome: str, floor: int,
        rare_chance: float = 0.08) -> MonsterDefinition:
    """Choose a biome family, with a small chance for its rare variant."""
    if type(floor) is not int or floor < 1:
        raise ValueError("Monster floor must be a positive integer")
    if not 0 <= rare_chance <= 1:
        raise ValueError("Rare encounter chance must be between zero and one")
    available = tuple(
        monster for monster in MONSTERS
        if monster.biome == biome and floor >= monster.minimum_floor
    )
    if not available:
        raise ValueError(f"No monsters are configured for biome: {biome}")
    rare_monsters = tuple(monster for monster in available if monster.rare)
    if rare_monsters and rng.random() < rare_chance:
        return rng.choice(rare_monsters)
    common_monsters = tuple(
        monster for monster in available if not monster.rare
    )
    return rng.choice(common_monsters or available)
