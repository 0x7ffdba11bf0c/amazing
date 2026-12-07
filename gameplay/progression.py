"""Playable classes and run-level progression rules."""

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Optional

from content.registry import ContentValidationError, load_json_registry
from gameplay.classes import get_character_class

PROGRESSION_FIELDS = (
    "key", "max_level", "base_xp", "growth_rate",
    "enemy_floor_bonus", "rare_enemy_bonus", "boss_base_xp",
    "boss_floor_xp", "rarity_weights", "rarity_min_level",
    "shop_refreshes", "shop_refresh_base_cost",
)
PROGRESSION_TYPES = {
    "key": str,
    "max_level": int,
    "base_xp": int,
    "growth_rate": float,
    "enemy_floor_bonus": int,
    "rare_enemy_bonus": int,
    "boss_base_xp": int,
    "boss_floor_xp": int,
    "rarity_weights": dict,
    "rarity_min_level": dict,
    "shop_refreshes": int,
    "shop_refresh_base_cost": int,
}
PROGRESSION_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "progression.json",
    PROGRESSION_FIELDS,
    field_types=PROGRESSION_TYPES,
)
if len(PROGRESSION_DATA) != 1:
    raise ContentValidationError(
        "Progression settings must contain exactly one definition"
    )
PROGRESSION_CONFIG = PROGRESSION_DATA[0]
MAX_CHARACTER_LEVEL = int(PROGRESSION_CONFIG["max_level"])
if (MAX_CHARACTER_LEVEL < 2
        or int(PROGRESSION_CONFIG["base_xp"]) < 1
        or float(PROGRESSION_CONFIG["growth_rate"]) <= 1
        or int(PROGRESSION_CONFIG["enemy_floor_bonus"]) < 0
        or int(PROGRESSION_CONFIG["rare_enemy_bonus"]) < 0
        or int(PROGRESSION_CONFIG["boss_base_xp"]) < 0
        or int(PROGRESSION_CONFIG["boss_floor_xp"]) < 0
        or int(PROGRESSION_CONFIG["shop_refreshes"]) < 0
        or int(PROGRESSION_CONFIG["shop_refresh_base_cost"]) < 1):
    raise ContentValidationError("Progression settings contain invalid values")
RARITY_WEIGHTS = PROGRESSION_CONFIG["rarity_weights"]
RARITY_MIN_LEVEL = PROGRESSION_CONFIG["rarity_min_level"]
if (not isinstance(RARITY_WEIGHTS, dict)
        or set(RARITY_WEIGHTS) != {
            "common", "uncommon", "rare", "epic", "legendary"
        }
        or not isinstance(RARITY_MIN_LEVEL, dict)
        or set(RARITY_MIN_LEVEL) != set(RARITY_WEIGHTS)
        or any(type(weight) is not int or weight < 0
               for weight in RARITY_WEIGHTS.values())
        or sum(RARITY_WEIGHTS.values()) != 100
        or any(type(minimum) is not int
               or not 1 <= minimum <= MAX_CHARACTER_LEVEL
               for minimum in RARITY_MIN_LEVEL.values())):
    raise ContentValidationError("Progression rarity settings are invalid")


@dataclass(frozen=True)
class SkillDefinition:
    key: str
    name: str
    description: str
    required_level: int
    stat: str
    amount: int
    prerequisite: Optional[str] = None


SKILL_FIELDS = (
    "class_id", "key", "name", "description",
    "required_level", "stat", "amount", "prerequisite",
)
SKILL_TYPES = {
    "class_id": str,
    "key": str,
    "name": str,
    "description": str,
    "required_level": int,
    "stat": str,
    "amount": int,
}
SKILL_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "skills.json",
    SKILL_FIELDS,
    field_types=SKILL_TYPES,
)
SKILL_TREES: dict[str, tuple[SkillDefinition, ...]] = {}
VALID_SKILL_STATS = {
    "max_health", "armor", "weapon_damage", "bombs", "potions",
}
for definition in SKILL_DATA:
    class_id = str(definition["class_id"])
    prerequisite = definition["prerequisite"]
    if (prerequisite is not None
            and not isinstance(prerequisite, str)):
        raise ContentValidationError(
            f"{class_id}: invalid prerequisite for {definition['key']}"
        )
    skill = SkillDefinition(
        key=str(definition["key"]),
        name=str(definition["name"]),
        description=str(definition["description"]),
        required_level=int(definition["required_level"]),
        stat=str(definition["stat"]),
        amount=int(definition["amount"]),
        prerequisite=(
            str(prerequisite) if prerequisite is not None else None
        ),
    )
    if (skill.required_level < 1
            or skill.amount < 1
            or skill.stat not in VALID_SKILL_STATS):
        raise ContentValidationError(
            f"Invalid skill definition: {class_id}/{skill.key}"
        )
    SKILL_TREES[class_id] = (
        SKILL_TREES.get(class_id, ()) + (skill,)
    )
for class_id, skills in SKILL_TREES.items():
    get_character_class(class_id)
    keys = {skill.key for skill in skills}
    for skill in skills:
        if skill.prerequisite is not None and skill.prerequisite not in keys:
            raise ContentValidationError(
                f"Unknown prerequisite {skill.prerequisite} "
                f"for {class_id}/{skill.key}"
            )


def validate_skill_ranks(
        class_id: str, skill_ranks: dict[str, int],
        character_level: int, skill_points: int) -> None:
    """Reject skills that do not belong to the class or exceed its tree."""
    get_character_class(class_id)
    if (type(character_level) is not int or character_level < 1
            or type(skill_points) is not int or skill_points < 0
            or not isinstance(skill_ranks, dict)):
        raise ValueError("Character skill progression is invalid")
    skills = {skill.key: skill for skill in SKILL_TREES[class_id]}
    spent_points = 0
    for skill_key, rank in skill_ranks.items():
        skill = skills.get(skill_key)
        if skill is None or type(rank) is not int or rank != 1:
            raise ValueError("Character skill rank is invalid")
        if character_level < skill.required_level:
            raise ValueError("Character skill level requirement is unmet")
        if (skill.prerequisite is not None
                and skill_ranks.get(skill.prerequisite) != 1):
            raise ValueError("Character skill prerequisite is unmet")
        spent_points += rank
    if spent_points + skill_points != character_level - 1:
        raise ValueError("Character skill points do not match character level")


def available_skills(
        class_id: str, skill_ranks: dict[str, int],
        character_level: int, skill_points: int
        ) -> tuple[SkillDefinition, ...]:
    """Return skills that are unlocked by level and prerequisites."""
    validate_skill_ranks(
        class_id, skill_ranks, character_level, skill_points
    )
    if skill_points == 0:
        return ()
    return tuple(
        skill for skill in SKILL_TREES[class_id]
        if skill.key not in skill_ranks
        and character_level >= skill.required_level
        and (skill.prerequisite is None
             or skill_ranks.get(skill.prerequisite) == 1)
    )


def unlock_skill(
        class_id: str, skill_ranks: dict[str, int],
        character_level: int, skill_points: int, skill_key: str
        ) -> tuple[dict[str, int], int, SkillDefinition]:
    """Spend one earned point on an available class skill."""
    choices = available_skills(
        class_id, skill_ranks, character_level, skill_points
    )
    selected = next(
        (skill for skill in choices if skill.key == skill_key), None
    )
    if selected is None:
        raise ValueError(f"Skill is not available: {skill_key}")
    updated_ranks = dict(skill_ranks)
    updated_ranks[skill_key] = 1
    updated_points = skill_points - 1
    validate_skill_ranks(
        class_id, updated_ranks, character_level, updated_points
    )
    return updated_ranks, updated_points, selected


def experience_to_next_level(character_level: int) -> int:
    """Return the configured nonlinear XP threshold for the next level."""
    if (type(character_level) is not int
            or not 1 <= character_level <= MAX_CHARACTER_LEVEL):
        raise ValueError("Character level must be a positive integer")
    base_xp = int(PROGRESSION_CONFIG["base_xp"])
    growth_rate = float(PROGRESSION_CONFIG["growth_rate"])
    return math.ceil(base_xp * growth_rate ** (character_level - 1))


def award_experience(
        character_level: int, experience: int, amount: int
        ) -> tuple[int, int, int]:
    """Add run XP and return level, remainder XP, and talent points gained."""
    if (type(character_level) is not int
            or not 1 <= character_level <= MAX_CHARACTER_LEVEL
            or type(experience) is not int or experience < 0
            or type(amount) is not int or amount < 0):
        raise ValueError("Experience values must be non-negative integers")
    level = character_level
    if level == MAX_CHARACTER_LEVEL:
        return level, 0, 0
    remaining = experience + amount
    points_gained = 0
    while (level < MAX_CHARACTER_LEVEL
           and remaining >= experience_to_next_level(level)):
        remaining -= experience_to_next_level(level)
        level += 1
        points_gained += 1
    if level == MAX_CHARACTER_LEVEL:
        remaining = 0
    return level, remaining, points_gained


def enemy_experience(base_amount: int, floor: int, rare: bool = False) -> int:
    """Scale a monster's data-defined XP by floor and rare status."""
    if (type(base_amount) is not int or base_amount < 1
            or type(floor) is not int or floor < 1
            or type(rare) is not bool):
        raise ValueError("Monster XP inputs are invalid")
    return (
        base_amount
        + (floor - 1) * int(PROGRESSION_CONFIG["enemy_floor_bonus"])
        + (int(PROGRESSION_CONFIG["rare_enemy_bonus"]) if rare else 0)
    )


def boss_experience(floor: int, experience_bonus: int = 0) -> int:
    """Resolve boss XP using the progression catalog and boss data bonus."""
    if (type(floor) is not int or floor < 1
            or type(experience_bonus) is not int or experience_bonus < 0):
        raise ValueError("Boss XP inputs are invalid")
    return (
        int(PROGRESSION_CONFIG["boss_base_xp"])
        + floor * int(PROGRESSION_CONFIG["boss_floor_xp"])
        + experience_bonus
    )
