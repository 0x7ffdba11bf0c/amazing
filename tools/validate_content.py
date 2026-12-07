"""Load and validate every JSON-backed game content catalog."""

import sys


def main() -> int:
    try:
        from dungeon.biomes import BIOMES
        from dungeon.events import EVENTS
        from entities.bosses import BOSSES
        from entities.monsters import MONSTERS
        from gameplay.classes import ALL_CLASSES
        from gameplay.progression import SKILL_TREES
        from gameplay.loot import CHEST_DATA
        from gameplay.run_builds import SYNERGIES, UPGRADES
        from inventory.items import EQUIPMENT_DATA, GEAR_NAMES
        from inventory.rarity import RARITY_LIST

        if len(EQUIPMENT_DATA) < 100:
            raise ValueError("Expected at least 100 equipment definitions")
        if len(EVENTS) < 100:
            raise ValueError("Expected at least 100 dungeon events")
        if len(MONSTERS) < 100:
            raise ValueError("Expected at least 100 monster families")

        counts = {
            "biomes": len(BIOMES),
            "classes": len(ALL_CLASSES),
            "skill_trees": len(SKILL_TREES),
            "monsters": len(MONSTERS),
            "bosses": len(BOSSES),
            "equipment": len(EQUIPMENT_DATA),
            "equipment_tiers": len(GEAR_NAMES),
            "rarities": len(RARITY_LIST),
            "events": len(EVENTS),
            "chest_profiles": len(CHEST_DATA),
            "run_upgrades": len(UPGRADES),
            "build_synergies": len(SYNERGIES),
        }
        print("Content validation passed:")
        for name, count in counts.items():
            print(f"  {name}: {count}")
        return 0
    except Exception as error:
        print(f"Content validation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
