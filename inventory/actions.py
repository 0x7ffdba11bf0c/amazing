"""Compatibility helpers for chest and backpack equipment."""

from __future__ import annotations

import random
from typing import Optional
from inventory.equipment import (
    EquipmentLoadout,
    equip_item,
)
from inventory.inventory import Inventory
from inventory.items import (
    EquipmentItem,
    equipment_effect_for_name,
    equipment_set_for_name,
    roll_equipment,
)
from inventory.rarity import COMMON, RARITIES


def roll_chest_equipment(
        rng: random.Random, floor: int) -> tuple[str, str, int]:
    """Keep the original tuple API for saved runs and external callers."""
    item = roll_equipment(rng, floor)
    return item.slot, item.name, item.stat_value


def roll_chest_item(rng: random.Random, floor: int) -> EquipmentItem:
    """Roll a rarity-tagged item for the current floor."""
    return roll_equipment(rng, floor)


def _base_armor_stat(armor: int, armor_bonus: int) -> int:
    if (type(armor) is not int or type(armor_bonus) is not int
            or armor_bonus < 0 or armor < armor_bonus):
        raise ValueError("Armor values are invalid")
    return armor - armor_bonus


def equip_chest_gear(
        gear_type: str, gear_name: str, gear_stat: int,
        armor: int, armor_name: str, weapon_damage: int, weapon_name: str,
        force: bool = False, armor_bonus: int = 0
        ) -> tuple[int, str, int, str, str]:
    """Equip only an upgrade and describe the chest's equipment result."""
    rarity_key = {1: "common", 2: "rare", 3: "epic"}.get(gear_stat)
    if rarity_key is None:
        raise ValueError(f"Unknown equipment stat: {gear_stat}")
    rarity = RARITIES[rarity_key]
    effect, effect_power = equipment_effect_for_name(gear_name)
    set_key = equipment_set_for_name(gear_name)
    item = EquipmentItem(
        f"{gear_type}_{rarity.key}", gear_name, gear_type,
        rarity, gear_stat, effect, effect_power, set_key
    )
    base_armor = _base_armor_stat(armor, armor_bonus)
    result = equip_item(
        EquipmentLoadout(
            base_armor, armor_name, weapon_damage, weapon_name
        ),
        item, force
    )
    updated = result.loadout
    if result.equipped:
        if gear_type == "armor":
            updated = EquipmentLoadout(
                updated.armor, gear_name,
                updated.weapon_damage, updated.weapon_name
            )
        else:
            updated = EquipmentLoadout(
                updated.armor, updated.armor_name,
                updated.weapon_damage, gear_name
            )
    return (
        updated.armor + armor_bonus, updated.armor_name,
        updated.weapon_damage, updated.weapon_name, result.message
    )


def equip_chest_item(
        item: EquipmentItem, armor: int, armor_name: str,
        weapon_damage: int, weapon_name: str, force: bool = False,
        armor_bonus: int = 0
        ) -> tuple[int, str, int, str, str]:
    """Compare a typed item against its equipment slot and equip upgrades."""
    base_armor = _base_armor_stat(armor, armor_bonus)
    result = equip_item(
        EquipmentLoadout(
            base_armor, armor_name, weapon_damage, weapon_name
        ),
        item, force
    )
    loadout = result.loadout
    return (
        loadout.armor + armor_bonus, loadout.armor_name,
        loadout.weapon_damage, loadout.weapon_name, result.message
    )


def stored_equipment(
        slot: str, name: str, stat_value: int) -> Optional[EquipmentItem]:
    """Convert a legacy equipment slot into a backpack-ready item."""
    if name == "AUCUNE" or stat_value <= 0:
        return None
    base_name, _, rarity_text = name.partition(" [")
    rarity_label = rarity_text.rstrip("]").upper()
    rarity = next(
        (item for item in RARITIES.values()
         if item.label.upper() == rarity_label),
        COMMON,
    )
    effect, effect_power = equipment_effect_for_name(name)
    return EquipmentItem(
        f"legacy_{slot}_{base_name.casefold().replace(' ', '_')}",
        base_name, slot, rarity, stat_value, effect, effect_power,
        equipment_set_for_name(name),
    )


def equip_backpack_item(
        index: int, armor: int, armor_name: str, weapon_damage: int,
        weapon_name: str, backpack_items: list[EquipmentItem],
        armor_bonus: int = 0
        ) -> tuple[int, str, int, str, list[EquipmentItem], str]:
    """Equip a backpack item, returning the displaced gear to the bag."""
    if type(index) is not int or not 0 <= index < len(backpack_items):
        raise ValueError("Backpack item index is invalid")
    item = backpack_items[index]
    removed_items = backpack_items[:index] + backpack_items[index + 1:]
    base_armor = _base_armor_stat(armor, armor_bonus)
    loadout = EquipmentLoadout(
        base_armor, armor_name, weapon_damage, weapon_name
    )
    result = equip_item(loadout, item, force=True)
    if item.slot == "armor":
        displaced = stored_equipment(
            "armor", armor_name, base_armor
        )
    else:
        displaced = stored_equipment("weapon", weapon_name, weapon_damage)
    if displaced is not None:
        removed_items = list(
            Inventory(backpack_items=tuple(removed_items))
            .add_item(displaced).backpack_items
        )
    updated = result.loadout
    return (
        updated.armor + armor_bonus, updated.armor_name,
        updated.weapon_damage, updated.weapon_name,
        removed_items, result.message,
    )


def unequip_backpack_slot(
        slot: str, armor: int, armor_name: str, weapon_damage: int,
        weapon_name: str, backpack_items: list[EquipmentItem],
        armor_bonus: int = 0
        ) -> tuple[int, str, int, str, list[EquipmentItem], str]:
    """Move one equipped item into the backpack without losing its traits."""
    if slot == "armor":
        base_armor = _base_armor_stat(armor, armor_bonus)
        item = stored_equipment("armor", armor_name, base_armor)
        if item is None:
            return (
                armor, armor_name, weapon_damage, weapon_name,
                backpack_items, "Aucune armure equipee."
            )
        updated_items = Inventory(
            backpack_items=tuple(backpack_items)
        ).add_item(item).backpack_items
        return (
            armor_bonus, "AUCUNE", weapon_damage, weapon_name,
            list(updated_items), f"Range: {item.display_name}."
        )
    if slot == "weapon":
        item = stored_equipment("weapon", weapon_name, weapon_damage)
        if item is None:
            return (
                armor, armor_name, weapon_damage, weapon_name,
                backpack_items, "Aucune arme equipee."
            )
        updated_items = Inventory(
            backpack_items=tuple(backpack_items)
        ).add_item(item).backpack_items
        return (
            armor, armor_name, 0, "AUCUNE",
            list(updated_items), f"Range: {item.display_name}."
        )
    raise ValueError(f"Unknown equipment slot: {slot}")
