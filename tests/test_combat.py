"""Focused tests for combat affinity priority and guard stacking."""

import unittest
from unittest.mock import patch

from dungeon.biomes import BIOMES
from gameplay.affinities import (
    AFFINITIES,
    AffinityDefinition,
    damage_multiplier,
)
from gameplay.combat import consume_first_hit_ward
from gameplay.combat import enemy_intent_for_turn
from entities.bosses import BOSSES


class CombatRulesTests(unittest.TestCase):
    def test_affinity_strength_overrides_defender_resistance(self) -> None:
        self.assertIn("nature", AFFINITIES["earth"].resistant_to)
        self.assertIn("earth", AFFINITIES["nature"].strong_against)
        self.assertEqual(damage_multiplier("nature", "earth"), 2.0)

    def test_immunity_overrides_strength_and_resistance(self) -> None:
        attack = AffinityDefinition(
            "test_attack", (), frozenset({"test_target"}),
            frozenset(), frozenset(),
        )
        target = AffinityDefinition(
            "test_target", (), frozenset(), frozenset({"test_attack"}),
            frozenset({"test_attack"}),
        )
        with patch.dict(AFFINITIES, {
            attack.key: attack,
            target.key: target,
        }):
            self.assertEqual(
                damage_multiplier(attack.key, target.key), 0.0
            )

    def test_each_stacked_first_hit_ward_absorbs_one_hit(self) -> None:
        charges = 2
        outcomes = []
        for _ in range(3):
            charges, absorbed = consume_first_hit_ward(charges)
            outcomes.append(absorbed)

        self.assertEqual(outcomes, [True, True, False])
        self.assertEqual(charges, 0)

    def test_boss_telegraphs_are_data_driven_and_distinct(self) -> None:
        intervals = {boss.telegraph_interval for boss in BOSSES}
        self.assertEqual(intervals, {2, 3, 4, 5, 6, 7})
        phase_profiles = {
            tuple(
                (phase.health_threshold, phase.damage_bonus,
                 phase.poison_bonus)
                for phase in boss.phases
            )
            for boss in BOSSES
        }
        self.assertEqual(len(phase_profiles), len(BOSSES))
        for boss in BOSSES:
            heavy = enemy_intent_for_turn(
                boss.telegraph_interval,
                is_boss=True,
                affinity=boss.affinity,
                telegraph_interval=boss.telegraph_interval,
            )
            previous = enemy_intent_for_turn(
                boss.telegraph_interval - 1,
                is_boss=True,
                affinity=boss.affinity,
                telegraph_interval=boss.telegraph_interval,
            )
            self.assertEqual(heavy.name, "CHARGE TELEGRAPHIEE")
            self.assertEqual(previous.name, "ATTAQUE DU BOSS")

    def test_regular_enemy_telegraphs_vary_by_biome(self) -> None:
        intervals = {
            biome.enemy_telegraph_interval for biome in BIOMES
        }
        self.assertEqual(len(intervals), len(BIOMES))
        for biome in BIOMES:
            heavy = enemy_intent_for_turn(
                biome.enemy_telegraph_interval,
                affinity="neutral",
                telegraph_interval=biome.enemy_telegraph_interval,
            )
            previous = enemy_intent_for_turn(
                biome.enemy_telegraph_interval - 1,
                affinity="neutral",
                telegraph_interval=biome.enemy_telegraph_interval,
            )
            self.assertEqual(heavy.name, "CHARGE TELEGRAPHIEE")
            self.assertEqual(previous.name, "FRAPPE RAPIDE")


if __name__ == "__main__":
    unittest.main()
