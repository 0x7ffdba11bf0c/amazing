"""Focused tests for deterministic combat balance simulations."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from gameplay.classes import ALL_CLASSES, get_character_class
from gameplay.combat import DamageResolution
from gameplay.modes import MODES
from tools.balance import (
    attack_average,
    prepare_simulation_loadout,
    simulate_balance_scenarios,
    simulate_boss_balance_scenarios,
    simulate_boss_scenario,
    simulate_combat_scenario,
    simulate_prepared_combat_scenario,
)


class BalanceTests(unittest.TestCase):
    def test_attack_averages_are_bounded_and_deterministic(self) -> None:
        average = attack_average(1, weapon_bonus=1, samples=200)
        repeated = attack_average(1, weapon_bonus=1, samples=200)
        self.assertEqual(average, repeated)
        self.assertGreater(average, 1.0)
        self.assertLess(average, 5.0)

    def test_combat_scenarios_are_seeded_and_cover_modes(self) -> None:
        first = simulate_combat_scenario(
            "nightmare", "sentinelle", 2, 17, "quick"
        )
        self.assertEqual(
            first,
            simulate_combat_scenario(
                "nightmare", "sentinelle", 2, 17, "quick"
            ),
        )
        self.assertGreater(first.turns, 0)
        self.assertGreaterEqual(first.damage_taken, 0)
        boss = simulate_boss_scenario(
            "nightmare", "sentinelle", 2, 17, "quick"
        )
        self.assertEqual(
            boss,
            simulate_boss_scenario(
                "nightmare", "sentinelle", 2, 17, "quick"
            ),
        )
        self.assertGreater(boss.turns, 0)
        self.assertGreaterEqual(boss.damage_taken, 0)

        results = simulate_balance_scenarios(seed_count=1, max_floor=1)
        self.assertEqual(len(results), len(MODES) * len(ALL_CLASSES) * 2)
        self.assertEqual(
            {result.mode for result in results}, set(MODES)
        )
        bosses = simulate_boss_balance_scenarios(
            seed_count=1, max_floor=1
        )
        self.assertEqual(
            len(bosses), len(MODES) * len(ALL_CLASSES) * 2
        )
        with self.assertRaises(ValueError):
            simulate_combat_scenario(
                "story", "sentinelle", 6, 17, "quick"
            )
        with self.assertRaises(ValueError):
            simulate_boss_scenario(
                "story", "sentinelle", 6, 17, "quick"
            )
        with self.assertRaises(ValueError):
            simulate_balance_scenarios(seed_count=0)

    def test_damage_taken_counts_overkill(self) -> None:
        hero = get_character_class("sentinelle")
        monster = SimpleNamespace(
            affinity="neutral",
            roll_health=Mock(return_value=10_000),
        )
        raw_damage = hero.max_health + hero.armor + 3
        expected_damage = raw_damage - hero.armor
        with (
            patch("tools.balance.monster_for_encounter",
                  return_value=monster),
            patch("tools.balance.resolve_damage",
                  return_value=DamageResolution(
                      raw_damage, 1.0, False, "neutral"
                  )),
        ):
            outcome = simulate_combat_scenario(
                "endless", hero.key, 1, 21, "quick"
            )

        self.assertFalse(outcome.victory)
        self.assertEqual(outcome.damage_taken, expected_damage)

    def test_prepared_builds_use_progression_and_are_seeded(self) -> None:
        for hero in ALL_CLASSES:
            loadout = prepare_simulation_loadout(
                hero.key, 2, 31, "quick"
            )
            repeated = prepare_simulation_loadout(
                hero.key, 2, 31, "quick"
            )
            self.assertEqual(loadout, repeated)
            self.assertEqual(loadout.character_level, 4)
            self.assertIsNotNone(loadout.active_skill)
            self.assertGreater(loadout.weapon_damage, 0)
            self.assertGreater(loadout.potions, 0)
            self.assertGreater(loadout.bombs, 0)

        regular = simulate_prepared_combat_scenario(
            "story", "sentinelle", 2, 31, "quick"
        )
        self.assertEqual(
            regular,
            simulate_prepared_combat_scenario(
                "story", "sentinelle", 2, 31, "quick"
            ),
        )
        boss = simulate_prepared_combat_scenario(
            "story", "sentinelle", 2, 31, "heavy", is_boss=True
        )
        self.assertEqual(
            boss,
            simulate_prepared_combat_scenario(
                "story", "sentinelle", 2, 31, "heavy", is_boss=True
            ),
        )
        with self.assertRaises(ValueError):
            simulate_prepared_combat_scenario(
                "story", "sentinelle", 6, 31, "quick", is_boss=True
            )


if __name__ == "__main__":
    unittest.main()
