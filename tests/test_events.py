"""Focused tests for biome-specific event narrative."""

import random
import unittest

from dungeon.biomes import BIOMES, biome_for_floor
from dungeon.events import (
    EVENTS,
    apply_event_effects,
    dungeon_feature_id,
    event_accept_label,
    place_floor_events,
    random_dungeon_event,
    resolve_event_penalty,
    resolve_event_reward,
)
from dungeon.rooms import resolve_room_outcome


class EventNarrativeTests(unittest.TestCase):
    def test_dungeon_event_choices_have_bounded_rewards(self) -> None:
        self.assertEqual(
            resolve_event_reward("echo", True).experience, 0
        )
        self.assertEqual(
            resolve_event_reward("shrine", True).health, 2
        )
        self.assertEqual(
            resolve_event_reward("traveler", True).credits, 0
        )
        self.assertEqual(
            resolve_event_reward("echo", False).experience, 0
        )
        self.assertEqual(
            resolve_event_reward("echo", True).reveal_path, True
        )
        self.assertEqual(
            resolve_event_penalty("archives_04", True).health, 1
        )
        self.assertEqual(
            resolve_event_penalty("archives_03", True).credits, 0
        )
        self.assertEqual(
            resolve_event_penalty("archives_03", False).credits, 0
        )
        self.assertIn("-1 PV", event_accept_label("archives_04"))
        self.assertIn("+1 bomb", event_accept_label("archives_04"))
        self.assertEqual(
            event_accept_label("archives_01", potions=5),
            "ACCEPTER (+1 cr SECTEUR REVELE)"
        )
        self.assertEqual(
            event_accept_label(
                "shrine", potions=5, health=5, max_health=5, credits=0
            ),
            "ACCEPTER (+1 cr)"
        )
        self.assertEqual(
            event_accept_label(
                "mapmakers_fee", health=5, max_health=5, credits=0
            ),
            "ACCEPTER (CHEMIN DU BOSS)"
        )
        self.assertEqual(
            event_accept_label(
                "memory_urn", health=4, max_health=5
            ),
            "ACCEPTER (+12 XP / -1 PV)"
        )
        map_reward = resolve_event_reward("archives_02", True)
        self.assertTrue(map_reward.reveal_path)
        self.assertEqual(
            (
                map_reward.health,
                map_reward.credits,
                map_reward.experience,
                map_reward.potions,
                map_reward.bombs,
            ),
            (0, 0, 0, 0, 0),
        )
        self.assertIn("CHEMIN DU BOSS", event_accept_label("archives_02"))
        self.assertEqual(
            dungeon_feature_id("event", 2, (4, 5)),
            "event:2:4:5"
        )
        with self.assertRaises(ValueError):
            resolve_event_reward("unknown", True)
        self.assertGreaterEqual(len(EVENTS), 100)
        self.assertEqual(
            len({event["key"] for event in EVENTS}), len(EVENTS)
        )
        self.assertGreaterEqual(
            len({event["description"] for event in EVENTS}), 20
        )
        new_event_rewards = {
            "quiet_spring": (2, 0, 0, 0, 0, False, False),
            "buried_payroll": (0, 4, 0, 0, 0, False, False),
            "watchlight": (0, 0, 0, 0, 0, False, True),
            "mapmakers_fee": (0, 0, 0, 0, 0, True, False),
            "automaton_core": (0, 0, 0, 0, 1, False, False),
            "scout_stretcher": (1, 0, 0, 1, 0, False, False),
            "memory_urn": (0, 0, 12, 0, 0, False, False),
            "smugglers_cache": (0, 2, 0, 1, 0, False, False),
            "armory_rack": (0, 2, 0, 0, 1, False, False),
            "pilgrim_lantern": (0, 0, 0, 1, 0, False, True),
            "votive_ledger": (0, 2, 8, 0, 0, False, False),
            "shard_purse": (0, 4, 0, 0, 0, False, False),
        }
        for key, expected in new_event_rewards.items():
            reward = resolve_event_reward(key, True)
            self.assertEqual(
                (
                    reward.health, reward.credits, reward.experience,
                    reward.potions, reward.bombs,
                    reward.reveal_path, reward.reveal_area,
                ),
                expected,
                key,
            )
        first_secret_event = random_dungeon_event(random.Random(52))
        self.assertEqual(
            first_secret_event, random_dungeon_event(random.Random(52))
        )
        self.assertNotEqual(first_secret_event["key"], "traveler")

    def test_room_interactions_have_distinct_bounded_outcomes(self) -> None:
        self.assertEqual(
            resolve_room_outcome("sanctuary", "rest").health, 2
        )
        self.assertEqual(
            resolve_room_outcome("armory", "bomb").bombs, 1
        )
        self.assertTrue(
            resolve_room_outcome("observatory", "reveal").reveal_map
        )
        self.assertEqual(
            resolve_room_outcome("sanctuary", "leave").health, 0
        )
        with self.assertRaises(ValueError):
            resolve_room_outcome("observatory", "rest")

    def test_event_outcomes_apply_and_clamp_resources(self) -> None:
        updated = apply_event_effects(
            2, 5, 0, 0, 0,
            resolve_event_reward("archives_04", True),
            resolve_event_penalty("archives_04", True),
        )
        self.assertEqual(updated, (1, 0, 0, 1))

        updated = apply_event_effects(
            5, 5, 0, 5, 5,
            resolve_event_reward("archives_01", True),
            resolve_event_penalty("archives_01", True),
        )
        self.assertEqual(updated, (5, 1, 5, 5))

    def test_event_epilogues_are_unique_and_seeded(self) -> None:
        self.assertEqual(
            len({biome.event_epilogue for biome in BIOMES}),
            len(BIOMES),
        )
        events = [
            random_dungeon_event(random.Random(52), biome)
            for biome in BIOMES
        ]
        self.assertEqual(len({event["key"] for event in events}), 2)
        self.assertEqual(
            len({event["description"] for event in events}),
            len(BIOMES),
        )
        for event, biome in zip(events, BIOMES):
            self.assertTrue(
                str(event["description"]).endswith(biome.event_epilogue)
            )
            if biome.key == "glasswake":
                self.assertEqual(event["biome"], biome.key)
            else:
                self.assertNotIn("biome", event)

    def test_random_event_without_biome_keeps_base_content(self) -> None:
        event = random_dungeon_event(random.Random(52))
        original = next(
            definition for definition in EVENTS
            if definition["key"] == event["key"]
        )
        self.assertEqual(event, original)

    def test_floor_events_include_the_selected_biome_epilogue(self) -> None:
        grid = [[3 for _ in range(7)] for _ in range(7)]
        floor_events = place_floor_events(
            grid, (0, 0), (6, 6), root_seed=71, floor=2,
            limit=2, guarantee_traveler=True,
        )
        biome = biome_for_floor(71, 2)

        self.assertEqual(len(floor_events), 2)
        self.assertTrue(all(
            event.description.endswith(biome.event_epilogue)
            for event in floor_events
        ))

    def test_glasswake_floor_events_include_regional_and_shared_stories(
            self) -> None:
        seed = next(
            candidate for candidate in range(1000)
            if biome_for_floor(candidate, 2).key == "glasswake"
        )
        grid = [[3 for _ in range(7)] for _ in range(7)]
        floor_events = place_floor_events(
            grid, (0, 0), (6, 6), seed, 2,
            limit=3, guarantee_traveler=True,
        )

        self.assertEqual(len(floor_events), 3)
        self.assertEqual(
            sum(event.key == "traveler" for event in floor_events), 1
        )
        self.assertEqual(
            sum(event.key.startswith("glasswake_")
                for event in floor_events), 1
        )
        self.assertTrue(all(
            event.description.endswith("Au loin, le Phare creux cligne "
                                       "une fois sous la maree.")
            for event in floor_events
        ))


if __name__ == "__main__":
    unittest.main()
