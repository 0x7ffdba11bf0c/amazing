"""Integration tests for the Veille de verre content expansion."""

import random
import unittest

from dungeon.biomes import BIOMES_BY_KEY, biome_for_floor
from dungeon.events import EVENTS, random_dungeon_event
from entities.bosses import boss_for_biome
from entities.monsters import MONSTERS, monster_for_encounter
from gameplay.affinities import affinity_for_biome
from inventory.items import EQUIPMENT_DATA, equipment_set_for_name
from tools.balance import simulate_boss_scenario, simulate_combat_scenario
from ui.sprite_assets import BIOME_FLOORS, BIOME_WALLS, MAP_MONSTERS


class GlasswakeContentTests(unittest.TestCase):
    def test_biome_registers_a_progressive_bestiary_and_boss(self) -> None:
        biome = BIOMES_BY_KEY["glasswake"]
        monsters = [
            monster for monster in MONSTERS
            if monster.biome == biome.key
        ]
        boss = boss_for_biome(biome.key, 8)

        self.assertEqual(affinity_for_biome(biome.key), "arcane")
        self.assertEqual(biome.enemy_telegraph_interval, 7)
        self.assertEqual(len(monsters), 15)
        for floor in range(1, 9):
            monster = monster_for_encounter(
                random.Random(floor), biome.key, floor, rare_chance=0
            )
            self.assertLessEqual(monster.minimum_floor, floor)
            self.assertEqual(monster.biome, biome.key)
        self.assertEqual(boss.key, "hollow_lighthouse")
        self.assertEqual(
            [phase.key for phase in boss.phases],
            ["dormant", "tide", "flare", "black_sun"],
        )

    def test_region_events_and_equipment_are_registered_and_thematic(
            self) -> None:
        regional_events = [
            event for event in EVENTS
            if event.get("biome") == "glasswake"
        ]
        regional_equipment = [
            item for item in EQUIPMENT_DATA
            if item["set_key"] == "miroir"
        ]
        self.assertEqual(len(regional_events), 20)
        self.assertEqual(
            len({event["description"] for event in regional_events}), 20
        )
        event = random_dungeon_event(
            random.Random(52), BIOMES_BY_KEY["glasswake"]
        )
        self.assertEqual(event["biome"], "glasswake")
        self.assertEqual(len(regional_equipment), 6)
        self.assertEqual(
            {item["slot"] for item in regional_equipment},
            {"armor", "weapon"},
        )
        self.assertTrue(all(
            equipment_set_for_name(str(item["name"])) == "miroir"
            for item in regional_equipment
        ))

    def test_region_uses_deliberate_compatible_sprite_families(self) -> None:
        self.assertIn("glasswake", BIOME_FLOORS)
        self.assertIn("glasswake", BIOME_WALLS)
        self.assertGreaterEqual(len(MAP_MONSTERS["glasswake"]), 3)

    def test_new_region_runs_through_live_balance_simulators(self) -> None:
        seed = next(
            candidate for candidate in range(1000)
            if biome_for_floor(candidate, 1).key == "glasswake"
        )
        regular = simulate_combat_scenario(
            "endless", "sentinelle", 1, seed, "heavy"
        )
        boss = simulate_boss_scenario(
            "endless", "sentinelle", 1, seed, "heavy"
        )

        self.assertGreater(regular.turns, 0)
        self.assertGreater(boss.turns, 0)
        self.assertGreaterEqual(regular.damage_taken, 0)
        self.assertGreaterEqual(boss.damage_taken, 0)


if __name__ == "__main__":
    unittest.main()
