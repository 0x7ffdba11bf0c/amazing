"""Typed snapshot model for graphical run state."""

import random
from dataclasses import dataclass, field
from typing import Any

from inventory.items import EquipmentItem
from maze_generator import Cell, Grid


@dataclass
class RunState:
    mode: str
    character_class: str
    character_level: int
    experience: int
    skill_points: int
    skill_ranks: dict[str, int]
    cleared_features: set[str]
    seed: int
    grid: Grid
    entry: Cell
    exit: Cell
    position: Cell
    discovered: set[Cell]
    monsters: set[Cell]
    treasures: set[Cell]
    level: int
    health: int
    max_health: int
    potions: int
    bombs: int
    armor: int
    equipment_armor: int
    weapon_damage: int
    armor_name: str
    weapon_name: str
    credits: int
    score: int
    high_contrast: bool
    event_log: list[str]
    elapsed_seconds: int
    rng: random.Random
    backpack_items: tuple[EquipmentItem, ...] = ()
    upgrade_ranks: dict[str, int] = field(default_factory=dict)
    unlocked_synergies: tuple[str, ...] = ()
    pending_levelups: int = 0
    pending_upgrade_offers: tuple[str, ...] = ()
    floor_base_size: int = 20
    monster_sprite_origins: dict[Cell, Cell] = field(default_factory=dict)

    @classmethod
    def from_snapshot(cls, snapshot: dict[str, Any]) -> "RunState":
        """Reconstruct a typed state from the compatibility save dictionary."""
        inventory = snapshot.get("inventory", {})
        equipment = (
            inventory.get("equipment", {})
            if isinstance(inventory, dict) else {}
        )
        armor_slot = (
            equipment.get("armor", {})
            if isinstance(equipment, dict) else {}
        )
        if not isinstance(armor_slot, dict):
            armor_slot = {}
        backpack_data = snapshot.get("backpack_items")
        if backpack_data is None and isinstance(inventory, dict):
            backpack_data = inventory.get("backpack", [])
        if backpack_data is None:
            backpack_data = []
        backpack_items = tuple(
            item if isinstance(item, EquipmentItem)
            else EquipmentItem.from_payload(item)
            for item in backpack_data
        )
        monster_positions = {
            tuple(point) for point in snapshot["monsters"]
        }
        origins_data = snapshot.get("monster_sprite_origins")
        if isinstance(origins_data, dict):
            monster_sprite_origins = {
                tuple(point): tuple(origin)
                for point, origin in origins_data.items()
            }
        elif isinstance(origins_data, list):
            monster_sprite_origins = {
                tuple(item[0]): tuple(item[1])
                for item in origins_data
            }
        else:
            monster_sprite_origins = {
                point: point for point in monster_positions
            }
        for point in monster_positions:
            monster_sprite_origins.setdefault(point, point)
        return cls(
            mode=snapshot["mode"],
            character_class=snapshot.get("character_class", "sentinelle"),
            character_level=snapshot.get("character_level", 1),
            experience=snapshot.get("experience", 0),
            skill_points=snapshot.get("skill_points", 0),
            skill_ranks=dict(snapshot.get("skill_ranks", {})),
            cleared_features=set(snapshot.get("cleared_features", [])),
            seed=snapshot["seed"],
            grid=snapshot["grid"],
            entry=tuple(snapshot["entry"]),
            exit=tuple(snapshot["exit"]),
            position=tuple(snapshot["position"]),
            discovered={tuple(point) for point in snapshot["discovered"]},
            monsters=monster_positions,
            treasures={tuple(point) for point in snapshot["treasures"]},
            level=snapshot["level"],
            health=snapshot["health"],
            max_health=snapshot["max_health"],
            potions=snapshot["potions"],
            bombs=snapshot["bombs"],
            armor=snapshot.get("armor", 0),
            equipment_armor=snapshot.get(
                "equipment_armor",
                armor_slot.get("base_value", snapshot.get("armor", 0)),
            ),
            weapon_damage=snapshot.get("weapon_damage", 0),
            armor_name=snapshot.get("armor_name", "AUCUNE"),
            weapon_name=snapshot.get("weapon_name", "AUCUNE"),
            credits=snapshot["credits"],
            score=snapshot["score"],
            high_contrast=snapshot.get("high_contrast", False),
            event_log=list(snapshot["event_log"]),
            elapsed_seconds=snapshot["elapsed_seconds"],
            rng=snapshot["rng"],
            backpack_items=backpack_items,
            upgrade_ranks=dict(snapshot.get("upgrade_ranks", {})),
            unlocked_synergies=tuple(
                snapshot.get("unlocked_synergies", ())
            ),
            pending_levelups=snapshot.get("pending_levelups", 0),
            pending_upgrade_offers=tuple(
                snapshot.get("pending_upgrade_offers", ())
            ),
            floor_base_size=snapshot.get(
                "floor_base_size",
                max(20, len(snapshot["grid"]), len(snapshot["grid"][0])),
            ),
            monster_sprite_origins=monster_sprite_origins,
        )

    def to_snapshot(self) -> dict[str, Any]:
        """Serialize to the existing active-run checkpoint schema shape."""
        monster_sprite_origins = {
            point: self.monster_sprite_origins.get(point, point)
            for point in self.monsters
        }
        return {
            "mode": self.mode,
            "character_class": self.character_class,
            "character_level": self.character_level,
            "experience": self.experience,
            "skill_points": self.skill_points,
            "skill_ranks": dict(self.skill_ranks),
            "upgrade_ranks": dict(self.upgrade_ranks),
            "unlocked_synergies": list(self.unlocked_synergies),
            "pending_levelups": self.pending_levelups,
            "pending_upgrade_offers": list(self.pending_upgrade_offers),
            "floor_base_size": self.floor_base_size,
            "cleared_features": sorted(self.cleared_features),
            "seed": self.seed,
            "grid": self.grid,
            "entry": self.entry,
            "exit": self.exit,
            "position": self.position,
            "discovered": sorted(self.discovered),
            "monsters": sorted(self.monsters),
            "monster_sprite_origins": [
                [point, origin]
                for point, origin in sorted(
                    monster_sprite_origins.items()
                )
            ],
            "treasures": sorted(self.treasures),
            "level": self.level,
            "health": self.health,
            "max_health": self.max_health,
            "potions": self.potions,
            "bombs": self.bombs,
            "armor": self.armor,
            "equipment_armor": self.equipment_armor,
            "weapon_damage": self.weapon_damage,
            "armor_name": self.armor_name,
            "weapon_name": self.weapon_name,
            "credits": self.credits,
            "score": self.score,
            "high_contrast": self.high_contrast,
            "event_log": self.event_log,
            "elapsed_seconds": self.elapsed_seconds,
            "rng_state": self.rng.getstate(),
            "inventory": {
                "potions": self.potions,
                "bombs": self.bombs,
                "credits": self.credits,
                "equipment": {
                    "armor": {
                        "name": self.armor_name,
                        "value": self.armor,
                        "base_value": self.equipment_armor,
                    },
                    "weapon": {
                        "name": self.weapon_name,
                        "value": self.weapon_damage,
                    },
                },
                "backpack": [
                    item.to_payload() for item in self.backpack_items
                ],
            },
        }
