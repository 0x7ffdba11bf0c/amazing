"""Stat calculations shared by progression and combat systems."""

from gameplay.progression import SkillDefinition


def mitigate_damage(damage: int, armor: int) -> int:
    """Reduce an incoming hit while keeping combat damage meaningful."""
    return max(1, damage - max(0, armor))


def apply_character_level_up(
        stats: dict[str, int], levels_gained: int
        ) -> dict[str, int]:
    """Increase maximum health and restore the same amount on level-up."""
    if type(levels_gained) is not int or levels_gained < 0:
        raise ValueError("Levels gained must be a non-negative integer")
    updated = dict(stats)
    updated["max_health"] += levels_gained
    updated["health"] = min(
        updated["max_health"], updated["health"] + levels_gained
    )
    return updated


def apply_skill_effect(
        stats: dict[str, int], skill: SkillDefinition
        ) -> dict[str, int]:
    """Apply one unlocked passive effect to a copy of the run's stats."""
    updated = dict(stats)
    if skill.stat == "max_health":
        updated["max_health"] += skill.amount
        updated["health"] = min(
            updated["max_health"], updated["health"] + skill.amount
        )
    elif skill.stat in ("armor", "weapon_damage"):
        updated[skill.stat] += skill.amount
    elif skill.stat in ("potions", "bombs"):
        updated[skill.stat] = min(5, updated[skill.stat] + skill.amount)
    else:
        raise ValueError(f"Unsupported skill stat: {skill.stat}")
    return updated
