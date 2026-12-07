"""Equipment item definitions and floor-scaled chest drops."""

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from content.registry import ContentValidationError, load_json_registry
from inventory.rarity import RARITIES, Rarity, roll_rarity


@dataclass(frozen=True)
class EquipmentItem:
    key: str
    name: str
    slot: str
    rarity: Rarity
    stat_value: int
    effect: str = "none"
    effect_power: int = 0
    set_key: str = ""

    @property
    def display_name(self) -> str:
        """Return the item name with its tier shown to the player."""
        return f"{self.name} [{self.rarity.label}]"

    @property
    def effect_description(self) -> str:
        """Return the player-facing explanation for this item's trait."""
        descriptions = {
            "ward": f"Voile: {self.effect_power * 5}% anti-poison.",
            "thorns": f"Epines: renvoie {self.effect_power} PV/coup.",
            "regeneration": (
                "Regen: +1 PV tous les "
                f"{max(3, 9 - self.effect_power * 2)} tours."
            ),
            "venom": (
                f"Venin: {self.effect_power * 6}% de chance."
            ),
            "siphon": (
                f"Siphon: {self.effect_power * 10}% de vol PV."
            ),
            "focus": f"Focus: +{self.effect_power} EN/attaque.",
        }
        return descriptions.get(self.effect, "Aucun effet special.")

    def to_payload(self) -> dict[str, str | int]:
        """Return the JSON-safe inventory record for a stored gear item."""
        return {
            "key": self.key,
            "name": self.name,
            "slot": self.slot,
            "rarity": self.rarity.key,
            "stat_value": self.stat_value,
            "effect": self.effect,
            "effect_power": self.effect_power,
            "set_key": self.set_key,
        }

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "EquipmentItem":
        """Rebuild and validate one serialized backpack equipment item."""
        key = payload.get("key")
        name = payload.get("name")
        slot = payload.get("slot")
        rarity_key = payload.get("rarity")
        stat_value = payload.get("stat_value")
        effect = payload.get("effect")
        effect_power = payload.get("effect_power")
        set_key = payload.get("set_key", "")
        rarity = (
            RARITIES.get(rarity_key)
            if isinstance(rarity_key, str) else None
        )
        allowed_effects = {
            "armor": {"ward", "thorns", "regeneration"},
            "weapon": {"venom", "siphon", "focus"},
        }
        valid_sets = {
            str(item["set_key"]) for item in EQUIPMENT_DATA
            if item["set_key"]
        }
        if (not isinstance(key, str) or not key
                or not isinstance(name, str) or not name
                or slot not in allowed_effects
                or rarity is None
                or type(stat_value) is not int
                or not 1 <= stat_value <= 3
                or not isinstance(effect, str)
                or not isinstance(set_key, str)
                or (set_key and set_key not in valid_sets)
                or type(effect_power) is not int
                or (effect == "none" and effect_power != 0)
                or (effect != "none"
                    and (effect not in allowed_effects[slot]
                         or not 1 <= effect_power <= 3))):
            raise ValueError("Backpack equipment data is invalid")
        return cls(
            key, name, slot, rarity, stat_value, effect, effect_power,
            set_key
        )


EQUIPMENT_FIELDS = (
    "key", "name", "slot", "rarity_power", "effect", "effect_power",
    "set_key",
)
EQUIPMENT_TYPES = {
    "key": str,
    "name": str,
    "slot": str,
    "rarity_power": int,
    "effect": str,
    "effect_power": int,
    "set_key": str,
}
CONTENT_ROOT = Path(__file__).resolve().parents[1] / "content"
EQUIPMENT_DATA = tuple(
    definition
    for filename in ("equipment.json", "glasswake_equipment.json")
    for definition in load_json_registry(
        CONTENT_ROOT / filename,
        EQUIPMENT_FIELDS,
        field_types=EQUIPMENT_TYPES,
    )
)
EQUIPMENT_BY_TIER: dict[tuple[str, int], list[dict[str, object]]] = {}
GEAR_NAMES: dict[tuple[str, int], str] = {}
EQUIPMENT_BY_NAME: dict[str, tuple[str, int, str]] = {}
EFFECT_LABELS = {
    "ward": "VOILE",
    "thorns": "EPINES",
    "regeneration": "REGEN",
    "venom": "VENIN",
    "siphon": "SIPHON",
    "focus": "FOCUS",
}
for equipment in EQUIPMENT_DATA:
    slot = equipment["slot"]
    rarity_power = equipment["rarity_power"]
    effect = equipment["effect"]
    effect_power = equipment["effect_power"]
    set_key = equipment["set_key"]
    valid_effects = {
        "armor": {"ward", "thorns", "regeneration"},
        "weapon": {"venom", "siphon", "focus"},
    }
    if (slot not in ("armor", "weapon")
            or rarity_power not in (1, 2, 3)
            or effect not in valid_effects[slot]
            or type(effect_power) is not int
            or effect_power not in (1, 2, 3)
            or (set_key and set_key not in {
                "brume", "cendre", "racines", "givre", "eclipse",
                "astre", "silence", "veille", "abime", "serment",
                "miroir",
            })
            or not equipment["name"]):
        raise ContentValidationError(
            f"Invalid equipment definition: {equipment['key']}"
        )
    normalized_name = str(equipment["name"]).upper()
    if normalized_name in EQUIPMENT_BY_NAME:
        raise ContentValidationError(
            f"Duplicate equipment name: {equipment['name']}"
        )
    EQUIPMENT_BY_NAME[normalized_name] = (
        str(effect), int(effect_power), str(set_key)
    )
    gear_key = (slot, rarity_power)
    EQUIPMENT_BY_TIER.setdefault(gear_key, []).append(equipment)
    GEAR_NAMES.setdefault(gear_key, equipment["name"])
if set(GEAR_NAMES) != {
        (slot, power)
        for slot in ("armor", "weapon")
        for power in (1, 2, 3)}:
    raise ContentValidationError(
        "Equipment content must cover armor and weapon at every rarity"
    )


def equipment_effect_for_name(name: str) -> tuple[str, int]:
    """Resolve persisted display names back to their data-driven trait."""
    base_name = name.split(" [", 1)[0].strip().upper()
    effect, power, _ = EQUIPMENT_BY_NAME.get(
        base_name, ("none", 0, "")
    )
    return effect, power


def equipment_set_for_name(name: str) -> str:
    """Resolve the matching relic set from a persisted equipment name."""
    base_name = name.split(" [", 1)[0].strip().upper()
    return EQUIPMENT_BY_NAME.get(base_name, ("none", 0, ""))[2]


def equipment_effect_label(name: str) -> str:
    """Return a short HUD label for the trait encoded in a saved item name."""
    effect, power = equipment_effect_for_name(name)
    if effect not in EFFECT_LABELS:
        return ""
    return f"{EFFECT_LABELS[effect]} {power}"


def roll_equipment(
        rng: random.Random, floor: int,
        slot: Optional[str] = None) -> EquipmentItem:
    """Roll a compatible armor/weapon item and its floor rarity."""
    if slot is not None and slot not in ("armor", "weapon"):
        raise ValueError(f"Unknown equipment slot: {slot}")
    rarity = roll_rarity(rng, floor)
    selected_slot = (
        slot if slot is not None
        else "armor" if rng.random() < 0.5 else "weapon"
    )
    equipment = rng.choice(
        EQUIPMENT_BY_TIER[(selected_slot, rarity.power)]
    )
    effect_power = equipment["effect_power"]
    if type(effect_power) is not int:
        raise ContentValidationError("Equipment effect power is invalid")
    return EquipmentItem(
        str(equipment["key"]), str(equipment["name"]),
        selected_slot, rarity, rarity.power, str(equipment["effect"]),
        effect_power, str(equipment["set_key"])
    )
