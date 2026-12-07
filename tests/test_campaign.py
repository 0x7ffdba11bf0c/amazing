"""Integration checks for generated story-floor checkpoints."""

import random
import tempfile
import unittest
from pathlib import Path
from typing import Any

import save_manager
from core.game_state import RunState
from dungeon.events import dungeon_feature_id, resolve_event_reward
from gameplay.campaign import (
    advance_campaign_floor,
    generate_campaign_floor,
)
from tools.balance import simulate_prepared_combat_scenario


class CampaignTests(unittest.TestCase):
    def test_story_campaign_advances_and_resumes_after_boss_victories(
            self) -> None:
        seed = 51854
        floor_state = generate_campaign_floor(
            seed, 1, 20, (0, 0), "story"
        )
        health = 4
        max_health = 7
        potions = 1
        bombs = 1
        rng = random.Random(seed * 7919)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "story-run.json"
            for floor_number in range(1, 6):
                self.assertEqual(floor_state.level, floor_number)
                self.assertEqual(
                    sum(event.key == "traveler"
                        for event in floor_state.overlay.events),
                    1,
                )
                for event in floor_state.overlay.events:
                    resolve_event_reward(event.key, True)

                cleared = dungeon_feature_id(
                    "event", floor_number,
                    floor_state.overlay.events[0].position,
                )
                monster_sprite_origins = {
                    point: point for point in floor_state.monsters
                }
                if monster_sprite_origins:
                    first_monster = sorted(monster_sprite_origins)[0]
                    monster_sprite_origins[first_monster] = floor_state.entry
                snapshot: dict[str, Any] = {
                    "mode": "story",
                    "character_class": "sentinelle",
                    "character_level": 4,
                    "experience": 0,
                    "skill_points": 3,
                    "skill_ranks": {},
                    "upgrade_ranks": {"bulwark": 3},
                    "unlocked_synergies": [],
                    "pending_levelups": 0,
                    "pending_upgrade_offers": [],
                    "floor_base_size": 20,
                    "cleared_features": [cleared],
                    "seed": seed,
                    "grid": floor_state.grid,
                    "entry": floor_state.entry,
                    "exit": floor_state.exit,
                    "position": floor_state.entry,
                    "discovered": [floor_state.entry],
                    "monsters": sorted(floor_state.monsters),
                    "monster_sprite_origins": [
                        [point, origin]
                        for point, origin in sorted(
                            monster_sprite_origins.items()
                        )
                    ],
                    "treasures": sorted(floor_state.treasures),
                    "level": floor_number,
                    "health": health,
                    "max_health": max_health,
                    "potions": potions,
                    "bombs": bombs,
                    "armor": 4,
                    "equipment_armor": 1,
                    "weapon_damage": 0,
                    "armor_name": "ARMURE DE SENTINELLE",
                    "weapon_name": "AUCUNE",
                    "credits": 3,
                    "score": floor_number,
                    "high_contrast": False,
                    "event_log": [f"Etage {floor_number}"],
                    "elapsed_seconds": floor_number * 10,
                    "rng": rng,
                }
                serialized = RunState.from_snapshot(
                    snapshot
                ).to_snapshot()
                save_manager.write_save(path, serialized)
                loaded = save_manager.load_save(path)
                self.assertIsNotNone(loaded)
                if loaded is None:
                    self.fail(
                        f"Floor {floor_number} checkpoint could not load"
                    )

                restored = save_manager.restore_run_payload(loaded.payload)
                self.assertEqual(restored["level"], floor_number)
                self.assertEqual(restored["grid"], floor_state.grid)
                self.assertEqual(restored["monsters"],
                                 sorted(floor_state.monsters))
                self.assertEqual(
                    restored["monster_sprite_origins"],
                    monster_sprite_origins,
                )
                self.assertEqual(restored["treasures"],
                                 sorted(floor_state.treasures))
                self.assertEqual(restored["health"], health)
                self.assertEqual(restored["potions"], potions)
                self.assertEqual(restored["bombs"], bombs)
                self.assertEqual(restored["rng"].getstate(), rng.getstate())
                self.assertEqual(restored["armor"], 4)
                self.assertEqual(restored["equipment_armor"], 1)
                self.assertIn(cleared, restored["cleared_features"])
                self.assertEqual(restored["floor_base_size"], 20)

                boss_outcome = simulate_prepared_combat_scenario(
                    "story", "sentinelle", floor_number, seed,
                    "quick", is_boss=True,
                )
                self.assertTrue(boss_outcome.victory)
                post_boss_health = (
                    restored["health"] - boss_outcome.damage_taken
                )
                self.assertGreater(post_boss_health, 0)

                if floor_number == 5:
                    continue
                continuous = advance_campaign_floor(
                    seed, floor_number, floor_state.width, 20,
                    floor_state.entry, "story", post_boss_health, max_health,
                    potions, bombs,
                )
                resumed = advance_campaign_floor(
                    restored["seed"],
                    restored["level"],
                    len(restored["grid"][0]),
                    restored["floor_base_size"],
                    restored["entry"],
                    restored["mode"],
                    post_boss_health,
                    restored["max_health"],
                    restored["potions"],
                    restored["bombs"],
                )
                self.assertEqual(resumed.floor, continuous.floor)
                self.assertEqual(resumed.rng.getstate(),
                                 continuous.rng.getstate())
                self.assertEqual(resumed.health, continuous.health)
                self.assertEqual(resumed.potions, continuous.potions)
                self.assertEqual(resumed.bombs, continuous.bombs)

                floor_state = resumed.floor
                rng = resumed.rng
                health = resumed.health
                potions = resumed.potions
                bombs = resumed.bombs

        with self.assertRaisesRegex(ValueError, "floor limit"):
            advance_campaign_floor(
                seed, 5, floor_state.width, 20, floor_state.entry,
                "story", health, max_health, potions, bombs,
            )


if __name__ == "__main__":
    unittest.main()
