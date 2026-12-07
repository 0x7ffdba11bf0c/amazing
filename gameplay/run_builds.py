"""Data-driven run upgrades, weighted choices, and conditional synergies."""

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from content.registry import ContentValidationError, load_json_registry
from gameplay.progression import (
    MAX_CHARACTER_LEVEL,
    RARITY_MIN_LEVEL,
    RARITY_WEIGHTS,
)


@dataclass(frozen=True)
class UpgradeDefinition:
    key: str
    name: str
    description: str
    rarity: str
    category: str
    effect: str
    amount: float
    maximum_rank: int
    minimum_level: int
    weight: float
    icon: str


@dataclass(frozen=True)
class SynergyDefinition:
    key: str
    name: str
    description: str
    requirements: dict[str, int]
    effect: str
    amount: float


UPGRADE_FIELDS = (
    "key", "name", "description", "rarity", "category", "effect",
    "amount", "maximum_rank", "minimum_level", "weight", "icon",
)
UPGRADE_TYPES = {
    "key": str,
    "name": str,
    "description": str,
    "rarity": str,
    "category": str,
    "effect": str,
    "maximum_rank": int,
    "minimum_level": int,
    "icon": str,
}
UPGRADE_EFFECTS = {
    "damage_bonus", "magic_damage_bonus", "critical_chance",
    "critical_damage", "max_health", "armor", "xp_bonus",
    "credit_bonus", "elemental_bonus", "heal_bonus",
    "energy_discount", "first_hit_ward", "low_health_damage",
    "boss_damage_bonus", "status_chance_bonus",
}
UPGRADE_ICONS = {
    "sword", "heart", "coin", "shield", "rune", "potion", "book", "skull",
}
UPGRADE_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "upgrades.json",
    UPGRADE_FIELDS,
    field_types=UPGRADE_TYPES,
)
UPGRADES: dict[str, UpgradeDefinition] = {}
for item in UPGRADE_DATA:
    amount = item["amount"]
    weight = item["weight"]
    definition = UpgradeDefinition(
        key=str(item["key"]),
        name=str(item["name"]),
        description=str(item["description"]),
        rarity=str(item["rarity"]),
        category=str(item["category"]),
        effect=str(item["effect"]),
        amount=float(amount),
        maximum_rank=int(item["maximum_rank"]),
        minimum_level=int(item["minimum_level"]),
        weight=float(weight),
        icon=str(item["icon"]),
    )
    if (definition.rarity not in RARITY_WEIGHTS
            or definition.effect not in UPGRADE_EFFECTS
            or not definition.category
            or definition.icon not in UPGRADE_ICONS
            or not definition.name or not definition.description
            or isinstance(amount, bool)
            or not isinstance(amount, (int, float))
            or definition.amount <= 0
            or isinstance(weight, bool)
            or not isinstance(weight, (int, float))
            or definition.weight <= 0
            or not 1 <= definition.maximum_rank <= MAX_CHARACTER_LEVEL
            or not 1 <= definition.minimum_level <= MAX_CHARACTER_LEVEL):
        raise ContentValidationError(
            f"Invalid run upgrade definition: {definition.key}"
        )
    UPGRADES[definition.key] = definition

SYNERGY_FIELDS = (
    "key", "name", "description", "requirements", "effect", "amount",
)
SYNERGY_TYPES = {
    "key": str,
    "name": str,
    "description": str,
    "requirements": dict,
    "effect": str,
}
SYNERGY_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "synergies.json",
    SYNERGY_FIELDS,
    field_types=SYNERGY_TYPES,
)
SYNERGY_EFFECTS = UPGRADE_EFFECTS | {
    "skill_energy_refund", "boss_credit_bonus",
}
SYNERGIES: dict[str, SynergyDefinition] = {}
for item in SYNERGY_DATA:
    requirements = item["requirements"]
    amount = item["amount"]
    if (not requirements
            or any(
                key not in UPGRADES
                or type(rank) is not int
                or not 1 <= rank <= UPGRADES[key].maximum_rank
                for key, rank in requirements.items()
            )
            or item["effect"] not in SYNERGY_EFFECTS
            or isinstance(amount, bool)
            or not isinstance(amount, (int, float))
            or amount <= 0):
        raise ContentValidationError(
            f"Invalid build synergy definition: {item['key']}"
        )
    synergy = SynergyDefinition(
        key=str(item["key"]),
        name=str(item["name"]),
        description=str(item["description"]),
        requirements=dict(requirements),
        effect=str(item["effect"]),
        amount=float(amount),
    )
    SYNERGIES[synergy.key] = synergy


def validate_upgrade_ranks(upgrade_ranks: Any) -> dict[str, int]:
    """Validate and copy the acquired ranks for one run."""
    if not isinstance(upgrade_ranks, dict):
        raise ValueError("Run upgrade ranks must be a mapping")
    for key, rank in upgrade_ranks.items():
        definition = UPGRADES.get(key)
        if (definition is None or type(rank) is not int
                or not 1 <= rank <= definition.maximum_rank):
            raise ValueError("Run upgrade rank is invalid")
    return dict(upgrade_ranks)


def validate_synergies(
        upgrade_ranks: dict[str, int], unlocked: Any) -> list[str]:
    """Validate that saved synergies exactly match their requirements."""
    ranks = validate_upgrade_ranks(upgrade_ranks)
    if (not isinstance(unlocked, list)
            or any(not isinstance(key, str) for key in unlocked)
            or len(set(unlocked)) != len(unlocked)):
        raise ValueError("Unlocked build synergies are invalid")
    expected = {
        synergy.key for synergy in SYNERGIES.values()
        if all(ranks.get(key, 0) >= rank
               for key, rank in synergy.requirements.items())
    }
    if set(unlocked) != expected:
        raise ValueError("Unlocked build synergies do not match upgrade ranks")
    return list(unlocked)


def apply_upgrade(
        upgrade_ranks: dict[str, int], upgrade_key: str
        ) -> dict[str, int]:
    """Add one rank of an eligible upgrade without mutating its input."""
    ranks = validate_upgrade_ranks(upgrade_ranks)
    definition = UPGRADES.get(upgrade_key)
    if definition is None:
        raise ValueError(f"Unknown run upgrade: {upgrade_key}")
    if ranks.get(upgrade_key, 0) >= definition.maximum_rank:
        raise ValueError(
            f"Run upgrade is already at maximum rank: {upgrade_key}"
        )
    ranks[upgrade_key] = ranks.get(upgrade_key, 0) + 1
    return ranks


def unlocked_synergies(
        upgrade_ranks: dict[str, int],
        previous: list[str] | tuple[str, ...] = ()
        ) -> tuple[str, ...]:
    """Return activated synergy keys while retaining prior discoveries."""
    ranks = validate_upgrade_ranks(upgrade_ranks)
    known = set(previous)
    if known - SYNERGIES.keys():
        raise ValueError("Unknown previously unlocked synergy")
    active = {
        synergy.key for synergy in SYNERGIES.values()
        if all(ranks.get(key, 0) >= rank
               for key, rank in synergy.requirements.items())
    }
    return tuple(sorted(known | active))


def build_effects(
        upgrade_ranks: dict[str, int],
        synergy_keys: list[str] | tuple[str, ...] = ()
        ) -> dict[str, float]:
    """Aggregate run-upgrade and synergy effects into runtime modifiers."""
    ranks = validate_upgrade_ranks(upgrade_ranks)
    active_synergies = set(unlocked_synergies(ranks, synergy_keys))
    effects: dict[str, float] = {}
    for key, rank in ranks.items():
        definition = UPGRADES[key]
        effects[definition.effect] = (
            effects.get(definition.effect, 0.0)
            + definition.amount * rank
        )
    for key in active_synergies:
        synergy = SYNERGIES[key]
        effects[synergy.effect] = (
            effects.get(synergy.effect, 0.0) + synergy.amount
        )
    return effects


def run_attack_bonus(
        effects: dict[str, float], affinity: str,
        health: int, max_health: int, is_skill: bool = False,
        is_boss: bool = False) -> int:
    """Resolve run-build damage bonuses shared by attacks and skills."""
    bonus = int(effects.get("damage_bonus", 0.0))
    if affinity != "neutral":
        bonus += int(effects.get("elemental_bonus", 0.0))
    if is_skill:
        bonus += int(effects.get("magic_damage_bonus", 0.0))
    if health * 10 <= max_health * 3:
        bonus += int(effects.get("low_health_damage", 0.0))
    if is_boss:
        bonus += int(effects.get("boss_damage_bonus", 0.0))
    return bonus


def synergy_hint(
        upgrade_key: str, upgrade_ranks: dict[str, int]
        ) -> str:
    """Explain a synergy advanced or activated by a proposed upgrade."""
    definition = UPGRADES.get(upgrade_key)
    if definition is None:
        raise ValueError(f"Unknown run upgrade: {upgrade_key}")
    updated = dict(upgrade_ranks)
    updated[upgrade_key] = updated.get(upgrade_key, 0) + 1
    newly_unlocked = [
        synergy for synergy in SYNERGIES.values()
        if all(updated.get(key, 0) >= rank
               for key, rank in synergy.requirements.items())
        and not all(upgrade_ranks.get(key, 0) >= rank
                    for key, rank in synergy.requirements.items())
    ]
    for synergy in newly_unlocked:
        return f"Debloque: {synergy.name}"
    progress = [
        synergy for synergy in SYNERGIES.values()
        if upgrade_key in synergy.requirements
        and any(upgrade_ranks.get(key, 0) < rank
                for key, rank in synergy.requirements.items())
    ]
    if progress:
        synergy = max(
            progress,
            key=lambda item: sum(
                min(upgrade_ranks.get(key, 0), rank)
                for key, rank in item.requirements.items()
            ),
        )
        return f"Synergie possible: {synergy.name}"
    return ""


def roll_upgrade_choices(
        rng: random.Random, character_level: int, floor: int,
        upgrade_ranks: dict[str, int], count: int = 3
        ) -> tuple[UpgradeDefinition, ...]:
    """Choose distinct eligible upgrades with rarity and synergy weighting."""
    if (type(character_level) is not int
            or not 1 <= character_level <= MAX_CHARACTER_LEVEL
            or type(floor) is not int or floor < 1
            or type(count) is not int or count < 1):
        raise ValueError("Upgrade choice parameters are invalid")
    ranks = validate_upgrade_ranks(upgrade_ranks)
    candidates = [
        definition for definition in UPGRADES.values()
        if character_level >= definition.minimum_level
        and ranks.get(definition.key, 0) < definition.maximum_rank
        and character_level >= int(RARITY_MIN_LEVEL[definition.rarity])
    ]
    selected: list[UpgradeDefinition] = []
    while candidates and len(selected) < count:
        available_rarities = {
            definition.rarity for definition in candidates
        }
        rarities = [
            rarity for rarity in RARITY_WEIGHTS
            if rarity in available_rarities
        ]
        weights = [
            int(RARITY_WEIGHTS[rarity])
            * (1 + min(max(floor - 1, 0), 8) // 4
               if rarity in ("rare", "epic", "legendary") else 1)
            for rarity in rarities
        ]
        rarity = rng.choices(rarities, weights=weights, k=1)[0]
        pool = [
            definition for definition in candidates
            if definition.rarity == rarity
        ]
        candidate_weights: list[float] = []
        for definition in pool:
            hint = synergy_hint(definition.key, ranks)
            multiplier = 3.0 if hint.startswith("Debloque:") else (
                1.6 if hint else 1.0
            )
            candidate_weights.append(definition.weight * multiplier)
        choice = rng.choices(pool, weights=candidate_weights, k=1)[0]
        selected.append(choice)
        candidates.remove(choice)
    if len(selected) != count:
        raise ValueError("Not enough eligible run upgrades to offer")
    return tuple(selected)
