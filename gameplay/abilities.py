"""Data-driven active combat skills unlocked through class progression."""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from content.registry import ContentValidationError, load_json_registry
from gameplay.affinities import get_affinity
from gameplay.classes import get_character_class
from gameplay.progression import SKILL_TREES


@dataclass(frozen=True)
class CombatSkillDefinition:
    class_id: str
    key: str
    name: str
    description: str
    unlock_skill: str
    required_level: int
    energy_cost: int
    minimum_damage: int
    maximum_damage: int
    affinity: str
    effect: str
    status_key: str
    status_turns: int
    status_damage: int
    status_chance: float
    heal_amount: int


SKILL_FIELDS = (
    "class_id", "key", "name", "description", "unlock_skill",
    "required_level", "energy_cost", "minimum_damage", "maximum_damage",
    "affinity", "effect", "status_key", "status_turns", "status_damage",
    "status_chance", "heal_amount",
)
SKILL_TYPES = {
    "class_id": str,
    "key": str,
    "name": str,
    "description": str,
    "unlock_skill": str,
    "required_level": int,
    "energy_cost": int,
    "minimum_damage": int,
    "maximum_damage": int,
    "affinity": str,
    "effect": str,
    "status_key": str,
    "status_turns": int,
    "status_damage": int,
    "status_chance": float,
    "heal_amount": int,
}
SKILL_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "combat_skills.json",
    SKILL_FIELDS,
    id_field="key",
    field_types=SKILL_TYPES,
)
SKILL_EFFECTS = {"damage", "damage_status", "damage_guard", "drain"}
COMBAT_SKILLS: dict[str, CombatSkillDefinition] = {}
for item in SKILL_DATA:
    class_id = str(item["class_id"])
    get_character_class(class_id)
    affinity = str(item["affinity"])
    get_affinity(affinity)
    skill = CombatSkillDefinition(
        class_id=class_id,
        key=str(item["key"]),
        name=str(item["name"]),
        description=str(item["description"]),
        unlock_skill=str(item["unlock_skill"]),
        required_level=int(item["required_level"]),
        energy_cost=int(item["energy_cost"]),
        minimum_damage=int(item["minimum_damage"]),
        maximum_damage=int(item["maximum_damage"]),
        affinity=affinity,
        effect=str(item["effect"]),
        status_key=str(item["status_key"]),
        status_turns=int(item["status_turns"]),
        status_damage=int(item["status_damage"]),
        status_chance=float(item["status_chance"]),
        heal_amount=int(item["heal_amount"]),
    )
    class_skill_keys = {
        definition.key
        for definition in SKILL_TREES.get(class_id, ())
    }
    if (skill.unlock_skill not in class_skill_keys
            or skill.required_level < 1
            or skill.energy_cost < 1
            or skill.minimum_damage < 0
            or skill.maximum_damage < skill.minimum_damage
            or skill.effect not in SKILL_EFFECTS
            or skill.status_turns < 0
            or skill.status_damage < 0
            or not 0 <= skill.status_chance <= 1
            or skill.heal_amount < 0
            or (skill.effect == "damage_status"
                and (not skill.status_key or skill.status_turns < 1))
            or (skill.effect != "damage_status" and skill.status_key)
            or (skill.effect == "drain" and skill.heal_amount < 1)):
        raise ContentValidationError(
            f"Invalid combat skill definition: {skill.key}"
        )
    if class_id in COMBAT_SKILLS:
        raise ContentValidationError(
            f"Multiple active combat skills for class: {class_id}"
        )
    COMBAT_SKILLS[class_id] = skill


def available_combat_skill(
        class_id: str, character_level: int,
        skill_ranks: dict[str, int]) -> Optional[CombatSkillDefinition]:
    """Return the class skill when its matching passive has been unlocked."""
    get_character_class(class_id)
    if type(character_level) is not int or character_level < 1:
        raise ValueError("Character level must be a positive integer")
    if not isinstance(skill_ranks, dict):
        raise ValueError("Skill ranks must be a mapping")
    skill = COMBAT_SKILLS.get(class_id)
    if (skill is None or character_level < skill.required_level
            or skill_ranks.get(skill.unlock_skill) != 1):
        return None
    return skill
