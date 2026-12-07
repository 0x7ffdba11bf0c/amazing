"""Equipment slots and safe upgrade comparisons."""

from dataclasses import dataclass

from inventory.items import EquipmentItem


@dataclass(frozen=True)
class EquipmentLoadout:
    armor: int = 0
    armor_name: str = "AUCUNE"
    weapon_damage: int = 0
    weapon_name: str = "AUCUNE"


@dataclass(frozen=True)
class EquipmentResult:
    loadout: EquipmentLoadout
    equipped: bool
    message: str


def regeneration_interval(effect: str, power: int) -> int:
    """Return turns between armor regenerations, or zero without the trait."""
    if effect != "regeneration":
        return 0
    if type(power) is not int or not 1 <= power <= 3:
        raise ValueError("Regeneration power must be between 1 and 3")
    return max(3, 9 - power * 2)


def enemy_poison_chance(base_chance: float, effect: str,
                        power: int) -> float:
    """Apply the armor ward's bounded reduction to a telegraphed attack."""
    if not 0 <= base_chance <= 1:
        raise ValueError("Base poison chance must be between zero and one")
    if effect != "ward":
        return base_chance
    if type(power) is not int or not 1 <= power <= 3:
        raise ValueError("Ward power must be between 1 and 3")
    return max(0.0, base_chance - power * 0.05)


def reflected_damage(effect: str, power: int, enemy_health: int) -> int:
    """Resolve thorns without allowing reflected damage below zero health."""
    if type(enemy_health) is not int or enemy_health < 0:
        raise ValueError("Enemy health must be a non-negative integer")
    if effect != "thorns":
        return 0
    if type(power) is not int or not 1 <= power <= 3:
        raise ValueError("Thorns power must be between 1 and 3")
    return min(power, enemy_health)


def equip_item(
        loadout: EquipmentLoadout, item: EquipmentItem,
        force: bool = False) -> EquipmentResult:
    """Equip an item only when it improves the matching slot."""
    if item.slot == "armor":
        if not force and item.stat_value <= loadout.armor:
            return EquipmentResult(
                loadout, False,
                f"{item.display_name} trouvee, armure deja meilleure."
            )
        updated = EquipmentLoadout(
            item.stat_value, item.display_name,
            loadout.weapon_damage, loadout.weapon_name
        )
        return EquipmentResult(
            updated, True,
            f"Equipe: {item.display_name} (-{item.stat_value} degats); "
            f"{item.effect_description}"
        )
    if item.slot == "weapon":
        if not force and item.stat_value <= loadout.weapon_damage:
            return EquipmentResult(
                loadout, False,
                f"{item.display_name} trouvee, arme deja meilleure."
            )
        updated = EquipmentLoadout(
            loadout.armor, loadout.armor_name,
            item.stat_value, item.display_name
        )
        return EquipmentResult(
            updated, True,
            f"Equipee: {item.display_name} (+{item.stat_value} degats); "
            f"{item.effect_description}"
        )
    raise ValueError(f"Unknown equipment slot: {item.slot}")
