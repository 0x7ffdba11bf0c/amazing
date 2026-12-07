"""Unit tests for maze generation and file export."""

import json
import random
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

import a_maze_ing
import core.app_services as app_services
import gameplay.combat_scene as combat_scene
import save_manager
from ui.screens import battle as battle_screens
from ui.screens import menus as menu_screens
from ui.screens import popups as popup_screens
from ui.screens import terminal as terminal_screens
from content.registry import ContentValidationError, load_json_registry
from core.settings import DEFAULT_APP_SETTINGS, normalize_app_settings
from core.game_state import RunState
from audio import (
    AudioManager,
    DEFAULT_AUDIO_SETTINGS,
    normalize_audio_settings,
)
from dungeon.biomes import BIOMES, biome_for_floor, derive_subseed
from dungeon.events import resolve_event_reward
from dungeon.generator import (
    exclude_occupied_features,
    floor_maze_side_length,
    generate_dungeon_overlay,
)
from entities.bosses import (
    BOSSES,
    apply_boss_phase,
    boss_for_biome,
    boss_health_for_floor,
    boss_phase_for_health,
    load_boss_phases,
)
from entities.monsters import MONSTERS, monster_for_encounter
from inventory.equipment import (
    EquipmentLoadout,
    enemy_poison_chance,
    equip_item,
    reflected_damage,
    regeneration_interval,
)
from inventory.inventory import Inventory
from inventory.items import (
    EQUIPMENT_DATA,
    EQUIPMENT_BY_TIER,
    EquipmentItem,
    GEAR_NAMES,
    equipment_effect_for_name,
    equipment_effect_label,
    equipment_set_for_name,
    roll_equipment,
)
from inventory.rarity import COMMON, EPIC, RARE, roll_rarity
from maze_generator import MazeGenerator
from gameplay.campaign import (
    create_floor_overlay_avoiding_entities,
    create_graphical_floor,
    random_floor_exit,
)
from a_maze_ing import (
    ATTACK_ICONS,
    ATTACK_MOVES,
    append_game_log,
    can_move,
    choose_graphical_class,
    choose_graphical_save_slot,
    choose_graphical_skill,
    equip_backpack_item,
    equip_chest_item,
    equip_chest_gear,
    draw_graphical_maze,
    export_maze,
    mitigate_damage,
    pygame as game_pygame,
    recover_battle_energy,
    reveal_nearby,
    reveal_event_map,
    roll_attack_damage,
    roll_chest_equipment,
    load_app_settings,
    load_profile,
    load_run_history,
    save_app_settings,
    save_profile,
    should_autosave_checkpoint,
    show_graphical_settings,
    validate_maze,
    wait_for_battle_input,
    show_boss_victory,
)
from gameplay.classes import (
    DEFAULT_CLASS_ID,
    PLAYABLE_CLASSES,
    get_character_class,
)
from gameplay.abilities import available_combat_skill
from gameplay.affinities import damage_multiplier
from gameplay.combat import (
    EnemyIntent,
    consume_first_hit_ward,
    enemy_intent_for_turn,
    resolve_damage,
    resolve_weapon_trait,
)
from gameplay.loot import (
    CHEST_DATA,
    buy_potion,
    buy_shop_offer,
    roll_chest_reward,
    roll_merchant_type,
    roll_shop_offers,
    shop_refresh_cost,
    shop_offer_status,
)
from gameplay.run_builds import UPGRADES
import ui.sprite_assets as sprite_assets
from ui.sprite_assets import (
    BOSS_BAT,
    DUNGEON_EVENT_SPRITES,
    DUST_MOTES,
    equipment_sprite,
    monster_sprite,
)
from ui.themes import VISUAL_EFFECTS
from gameplay.modes import (
    MODES,
    daily_seed,
    difficulty_level,
    floor_population,
)
from gameplay.progression import (
    award_experience,
    available_skills,
    experience_to_next_level,
    enemy_experience,
    boss_experience,
    unlock_skill,
)
from gameplay.run_builds import (
    apply_upgrade,
    build_effects,
    roll_upgrade_choices,
    run_attack_bonus,
    unlocked_synergies,
)
from progression.meta_progression import (
    META_DEFAULTS,
    award_boss_progress,
    purchase_class_unlock,
    purchase_upgrade,
    award_story_completion,
    record_monster_discovery,
    starting_bonuses,
    validate_meta_progress,
)
from gameplay.status_effects import (
    StatusEffect,
    apply_status_effect,
    consume_action_block,
    create_status_effect,
    tick_status_effects,
)
from gameplay.stats import apply_character_level_up, apply_skill_effect
from save_manager import (
    SAVE_SLOT_COUNT,
    backup_path,
    clear_save,
    load_meta_progress_record,
    save_path_for_slot,
    write_meta_progress_record,
)
from saves.manager import (
    atomic_write,
    encode_envelope,
    save_path_for_slot as saves_slot_path,
    verified_payload,
    write_record as saves_write_record,
)
from saves.migrations import migrate_legacy_run_payload, restore_random_state
from ui.sprite_assets import player_sprite
from ui.generator import (
    draw_generator_preview,
    format_room_markers,
    generator_layout,
)
from ui.animations import damage_flash_alpha, ease_out_cubic
from ui.components import ActionChoice, next_focused_index
from ui.tooltips import Tooltip


class MazeTests(unittest.TestCase):
    @staticmethod
    def active_run_snapshot(score: int = 17) -> dict[str, Any]:
        grid, entry, exit_ = MazeGenerator.generate(8, 8, seed=4)
        return {
            "mode": "endless",
            "seed": 12,
            "grid": grid,
            "entry": entry,
            "exit": exit_,
            "position": (1, 0),
            "discovered": [(0, 0), (1, 0)],
            "monsters": [(2, 0)],
            "treasures": [(3, 0)],
            "level": 1,
            "health": 4,
            "max_health": 5,
            "potions": 1,
            "bombs": 2,
            "credits": 3,
            "score": score,
            "high_contrast": False,
            "event_log": ["Run commencee."],
            "elapsed_seconds": 18,
            "rng_state": random.Random(12).getstate(),
        }

    def test_seed_is_reproducible(self) -> None:
        first = MazeGenerator.generate(12, 10, 123, perfect=True)[0]
        second = MazeGenerator.generate(12, 10, 123, perfect=True)[0]
        self.assertEqual(first, second)

    def test_dungeon_overlay_is_seeded_and_leaves_maze_unchanged(self) -> None:
        grid, entry, exit_ = MazeGenerator.generate(
            12, 10, seed=123, perfect=False
        )
        original = [row[:] for row in grid]
        first = generate_dungeon_overlay(grid, entry, exit_, 42, 2)
        second = generate_dungeon_overlay(grid, entry, exit_, 42, 2)

        self.assertEqual(first, second)
        self.assertEqual(grid, original)
        self.assertIn(first.biome, BIOMES)
        self.assertTrue(first.secrets)
        self.assertTrue(first.rooms)
        self.assertTrue(first.events)
        self.assertEqual(len(first.events), 3)
        self.assertIn("traveler", {
            event.key for event in first.events
        })
        self.assertEqual(
            len({event.description for event in first.events}),
            len(first.events),
        )
        for floor in range(1, 11):
            floor_overlay = generate_dungeon_overlay(
                grid, entry, exit_, 42, floor
            )
            self.assertEqual(len(floor_overlay.events), 3)
            self.assertEqual(
                sum(event.key == "traveler"
                    for event in floor_overlay.events),
                1,
            )
        positions = (
            set(first.secrets)
            | {room.position for room in first.rooms}
            | {event.position for event in first.events}
        )
        self.assertEqual(len(positions), (
            len(first.secrets) + len(first.rooms) + len(first.events)
        ))
        self.assertNotIn(entry, positions)
        self.assertNotIn(exit_, positions)
        filtered = exclude_occupied_features(first, positions)
        self.assertFalse(filtered.secrets)
        self.assertFalse(filtered.rooms)
        self.assertFalse(filtered.events)

    def test_shop_is_relocated_around_occupied_floor_entities(self) -> None:
        grid, entry, exit_ = MazeGenerator.generate(
            12, 10, seed=123, perfect=False
        )
        for floor in range(1, 6):
            initial = generate_dungeon_overlay(
                grid, entry, exit_, 42, floor
            )
            initial_features = (
                set(initial.secrets)
                | {room.position for room in initial.rooms}
                | {event.position for event in initial.events}
            )
            merchant = next(
                event for event in initial.events
                if event.key == "traveler"
            )
            unrelated = next(
                (x, y)
                for y, row in enumerate(grid)
                for x in range(len(row))
                if (x, y) not in initial_features | {entry, exit_}
            )
            stable_overlay = create_floor_overlay_avoiding_entities(
                grid, entry, exit_, 42, floor, {unrelated}
            )
            self.assertEqual(stable_overlay, initial)

            overlay = create_floor_overlay_avoiding_entities(
                grid, entry, exit_, 42, floor, {merchant.position}
            )

            self.assertTrue(any(
                event.key == "traveler" for event in overlay.events
            ))
            self.assertNotIn(
                merchant.position,
                {event.position for event in overlay.events},
            )

        floor_grid, monsters, treasures = create_graphical_floor(
            12, 10, entry, exit_, 1, 42, set()
        )
        populated_overlay = generate_dungeon_overlay(
            floor_grid, entry, exit_, 42, 1, monsters | treasures
        )
        merchant = next(
            event for event in populated_overlay.events
            if event.key == "traveler"
        )
        self.assertNotIn(merchant.position, monsters | treasures)

    def test_dungeon_subseeds_validate_and_separate_namespaces(self) -> None:
        self.assertEqual(
            derive_subseed(42, 3, "rooms"),
            derive_subseed(42, 3, "rooms")
        )
        self.assertNotEqual(
            derive_subseed(42, 3, "rooms"),
            derive_subseed(42, 3, "events")
        )
        self.assertIn(biome_for_floor(42, 3), BIOMES)
        with self.assertRaises(ValueError):
            derive_subseed(True, 1, "rooms")
        with self.assertRaises(ValueError):
            biome_for_floor(42, 0)

    def test_map_events_reveal_the_boss_path_or_nearby_area(self) -> None:
        grid, entry, exit_ = MazeGenerator.generate(
            12, 10, seed=82, perfect=True
        )
        path = MazeGenerator.shortest_path(grid, entry, exit_)
        discovered: set[tuple[int, int]] = set()

        message = reveal_event_map(
            grid, entry, exit_, discovered,
            resolve_event_reward("archives_02", True),
        )

        self.assertEqual(message, "Chemin vers le boss revele.")
        self.assertTrue(set(path).issubset(discovered))
        self.assertIn(exit_, discovered)

        discovered.clear()
        message = reveal_event_map(
            grid, entry, exit_, discovered,
            resolve_event_reward("archives_01", True),
        )
        self.assertEqual(message, "Secteur voisin revele.")
        self.assertIn(entry, discovered)
        self.assertIn((min(5, len(grid[0]) - 1), entry[1]), discovered)

    def test_perfect_maze_is_valid_and_connected(self) -> None:
        grid, entry, exit_ = MazeGenerator.generate(
            12, 10, 42, perfect=True
        )
        self.assertTrue(validate_maze(grid))
        self.assertTrue(MazeGenerator.shortest_path(grid, entry, exit_))

    def test_pacman_mode_has_loops(self) -> None:
        grid, _, _ = MazeGenerator.generate(
            12, 10, 42, perfect=False
        )
        self.assertTrue(validate_maze(grid))
        # A connected tree has V-1 edges; a looped graph has more.
        blocked = MazeGenerator.pattern_cells(len(grid[0]), len(grid))
        free_cells = len(grid) * len(grid[0]) - len(blocked)
        edges = 0
        for y, row in enumerate(grid):
            for x, value in enumerate(row):
                if x + 1 < len(row) and not value & MazeGenerator.E:
                    edges += 1
                if y + 1 < len(grid) and not value & MazeGenerator.S:
                    edges += 1
        self.assertGreater(edges, free_cells - 1)

    def test_export_file(self) -> None:
        grid, entry, exit_ = MazeGenerator.generate(
            8, 8, 7, perfect=True
        )
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "maze.txt"
            export_maze(str(target), grid, entry, exit_)
            content = target.read_text(encoding="utf-8")
            self.assertIn("\n\n", content)
            self.assertEqual(len(content.splitlines()[0]), 8)
            imported_grid, imported_entry, imported_exit = (
                MazeGenerator.parse_export(content)
            )
            self.assertEqual(imported_grid, grid)
            self.assertEqual((imported_entry, imported_exit),
                             (entry, exit_))

    def test_maze_algorithms_and_import_validation(self) -> None:
        prim_grid, entry, exit_ = MazeGenerator.generate(
            12, 10, seed=77, perfect=True, algorithm="prim"
        )
        repeated, _, _ = MazeGenerator.generate(
            12, 10, seed=77, perfect=True, algorithm="prim"
        )
        self.assertEqual(prim_grid, repeated)
        self.assertTrue(validate_maze(prim_grid))
        self.assertTrue(MazeGenerator.shortest_path(
            prim_grid, entry, exit_
        ))
        blocked = MazeGenerator.pattern_cells(12, 10)
        free_cells = 12 * 10 - len(blocked)
        open_edges = sum(
            not value & direction
            for y, row in enumerate(prim_grid)
            for x, value in enumerate(row)
            for direction, nx, ny in (
                (MazeGenerator.E, x + 1, y),
                (MazeGenerator.S, x, y + 1),
            )
            if nx < 12 and ny < 10
        )
        self.assertEqual(open_edges, free_cells - 1)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "prim-maze.txt"
            export_maze(str(target), prim_grid, entry, exit_)
            imported = MazeGenerator.parse_export(
                target.read_text(encoding="utf-8")
            )
        self.assertEqual(imported, (prim_grid, entry, exit_))
        with self.assertRaises(ValueError):
            MazeGenerator.generate(12, 10, algorithm="unknown")
        with self.assertRaises(ValueError):
            MazeGenerator.parse_export("GG\n\n0,0\n1,0\nE\n")

    def test_generator_viewport_zoom_pan_and_room_serialization(self) -> None:
        layout = generator_layout((800, 720), (20, 15), 1.0, (0, 0))
        point = (
            layout.board_x + 3 * layout.cell_size + 1,
            layout.board_y + 4 * layout.cell_size + 1,
        )
        self.assertEqual(layout.cell_at(point), (3, 4))

        zoomed = generator_layout((800, 720), (20, 15), 2.0, (-10000, 0))
        self.assertLessEqual(
            zoomed.board_x + zoomed.columns * zoomed.cell_size,
            zoomed.viewport[0] + zoomed.viewport[2],
        )
        self.assertEqual(
            format_room_markers({(3, 2), (1, 0)}), "1,0\n3,2\n"
        )

    def test_invalid_size(self) -> None:
        with self.assertRaises(ValueError):
            MazeGenerator.generate(1, 5)

    def test_can_move_respects_maze_walls(self) -> None:
        grid = [[MazeGenerator.N | MazeGenerator.E
                 | MazeGenerator.S | MazeGenerator.W,
                 MazeGenerator.N | MazeGenerator.E
                 | MazeGenerator.S | MazeGenerator.W]]
        grid[0][0] &= ~MazeGenerator.E
        grid[0][1] &= ~MazeGenerator.W
        self.assertTrue(can_move(grid, (0, 0), "E"))
        self.assertFalse(can_move(grid, (1, 0), "E"))

    def test_graphical_floor_is_reproducible_and_scales(self) -> None:
        pattern = MazeGenerator.pattern_cells(12, 10)
        first = create_graphical_floor(
            12, 10, (0, 0), (11, 9), 1, 42, pattern
        )
        replay = create_graphical_floor(
            12, 10, (0, 0), (11, 9), 1, 42, pattern
        )
        later = create_graphical_floor(
            12, 10, (0, 0), (11, 9), 5, 42, pattern
        )
        overlay = generate_dungeon_overlay(
            first[0], (0, 0), (11, 9), 42, 1
        )
        feature_cells = set(overlay.secrets)
        feature_cells.update(room.position for room in overlay.rooms)
        feature_cells.update(event.position for event in overlay.events)

        self.assertEqual(first, replay)
        self.assertGreater(len(later[1]), len(first[1]))
        self.assertFalse(later[1] & later[2])
        self.assertFalse(feature_cells & (first[1] | first[2]))

    def test_floor_exits_are_seeded_varied_and_avoid_the_pattern(self) -> None:
        width, height = 40, 30
        entry = (0, 0)
        pattern = MazeGenerator.pattern_cells(width, height)
        exits = [
            random_floor_exit(width, height, entry, pattern, 942, floor)
            for floor in range(1, 9)
        ]

        self.assertEqual(
            exits,
            [
                random_floor_exit(
                    width, height, entry, pattern, 942, floor
                )
                for floor in range(1, 9)
            ],
        )
        self.assertGreater(len(set(exits)), 1)
        for exit_ in exits:
            self.assertNotEqual(exit_, entry)
            self.assertNotIn(exit_, pattern)
            self.assertGreaterEqual(
                abs(exit_[0] - entry[0]) + abs(exit_[1] - entry[1]),
                (width + height) // 4,
            )
        grid, _, _ = create_graphical_floor(
            width, height, entry, exits[0], 1, 942, pattern
        )
        self.assertEqual(
            MazeGenerator.shortest_path(grid, entry, exits[0])[-1],
            exits[0],
        )

    def test_floor_maze_sizes_grow_deterministically_to_fifty(self) -> None:
        sizes = [
            floor_maze_side_length(51854, floor)
            for floor in range(1, 12)
        ]

        self.assertEqual(sizes[0], 20)
        self.assertEqual(sizes[9], 50)
        self.assertTrue(all(
            previous < current
            for previous, current in zip(sizes, sizes[1:])
        ))
        self.assertEqual(
            sizes,
            [
                floor_maze_side_length(51854, floor)
                for floor in range(1, 12)
            ],
        )
        self.assertEqual(floor_maze_side_length(51854, 1, 30), 30)
        self.assertEqual(floor_maze_side_length(51854, 10, 30), 50)
        with self.assertRaises(ValueError):
            floor_maze_side_length(51854, 0)

    def test_dark_fantasy_equipment_icons_cover_the_gear_registry(
            self) -> None:
        icons = [
            equipment_sprite(str(item["slot"]), str(item["name"]))
            for item in EQUIPMENT_DATA
        ]

        self.assertTrue(all(icon.path.is_file() for icon in icons))
        self.assertEqual(
            equipment_sprite("weapon", "DAGUE DE FER").path.name,
            "RingedDagger.png",
        )
        self.assertEqual(
            equipment_sprite("armor", "ARMURE DES VEILLEURS").path.name,
            "BroadBreastplate.png",
        )

    def test_registered_sprites_use_existing_generic_asset_folders(
            self) -> None:
        paths: set[Path] = set()

        def collect(value: object) -> None:
            if isinstance(value, sprite_assets.SpriteSpec):
                paths.add(value.path)
            elif isinstance(value, dict):
                for item in value.values():
                    collect(item)
            elif isinstance(value, (tuple, list, set)):
                for item in value:
                    collect(item)

        for value in vars(sprite_assets).values():
            collect(value)

        self.assertTrue(paths)
        expected_folders = {"cave", "ennemies", "players", "items", "ui"}
        for path in paths:
            self.assertTrue(path.is_file(), f"Missing sprite: {path}")
            self.assertIn(
                path.relative_to(sprite_assets.ASSET_ROOT).parts[0],
                expected_folders,
            )

    def test_graphical_floor_has_increased_monster_density(self) -> None:
        pattern = MazeGenerator.pattern_cells(40, 30)
        _, monsters, _ = create_graphical_floor(
            40, 30, (0, 0), (39, 29), 1, 42, pattern
        )

        self.assertEqual(len(monsters), 12)

    def test_game_log_keeps_only_recent_events(self) -> None:
        event_log: list[str] = []
        for event_number in range(10):
            append_game_log(event_log, f"event-{event_number}")

        self.assertEqual(len(event_log), 8)
        self.assertEqual(event_log[0], "event-2")
        self.assertEqual(event_log[-1], "event-9")

    def test_terminal_adventure_opens_treasure_after_entering_its_cell(
            self) -> None:
        class TreasureRng:
            sample_calls = 0

            def sample(
                    self, population: list[tuple[int, int]], k: int
            ) -> list[tuple[int, int]]:
                self.sample_calls += 1
                if self.sample_calls == 1:
                    candidates = [
                        cell for cell in population if cell != (1, 0)
                    ]
                else:
                    candidates = [(1, 0)] + [
                        cell for cell in population if cell != (1, 0)
                    ]
                return candidates[:k]

            @staticmethod
            def random() -> float:
                return 0.0

            @staticmethod
            def randint(_minimum: int, maximum: int) -> int:
                return maximum

        maze = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
        rng = TreasureRng()
        commands = ["d", "1", "q"]
        output = StringIO()
        with (
            patch.object(a_maze_ing.random, "Random", return_value=rng),
            patch.object(terminal_screens, "render", return_value="maze"),
            patch.object(terminal_screens, "show_level_art"),
            patch.object(terminal_screens, "show_treasure_art"),
            patch.object(terminal_screens, "read_key",
                         side_effect=lambda _prompt="": commands.pop(0)),
            redirect_stdout(output),
        ):
            a_maze_ing.play_adventure(
                maze, (0, 0), (2, 2), set(), 44, seed=3
            )

        self.assertIn("Un coffre ancien murmure", output.getvalue())
        self.assertIn(
            "Tresor: +7 credits et +1 potion.", output.getvalue()
        )
        self.assertEqual(commands, [])

    def test_terminal_shop_respects_consumable_capacity(self) -> None:
        inventory = {"potions": 5, "bombes": 4, "armure": 0, "relique": 0}
        output = StringIO()
        with patch.object(terminal_screens, "read_key", return_value="1"):
            with redirect_stdout(output):
                credits, inventory, max_health = a_maze_ing.show_shop(
                    10, inventory, 5
                )
        self.assertEqual(
            (credits, inventory["potions"], max_health), (10, 5, 5)
        )

        with patch.object(terminal_screens, "read_key", return_value="2"):
            with redirect_stdout(output):
                credits, inventory, _ = a_maze_ing.show_shop(
                    10, inventory, 5
                )
        self.assertEqual((credits, inventory["bombes"]), (6, 5))

    def test_terminal_adventure_ends_immediately_on_fatal_treasure(
            self) -> None:
        class FatalTreasureRng:
            sample_calls = 0
            monster_healths = iter((4, 2))

            def sample(
                    self, population: list[tuple[int, int]], k: int
            ) -> list[tuple[int, int]]:
                self.sample_calls += 1
                if self.sample_calls == 1:
                    fixed = [(1, 0), (2, 0)]
                    fillers = [
                        cell for cell in population
                        if cell not in fixed and cell != (3, 0)
                    ]
                    return (fixed + fillers)[:k]
                fixed = [(3, 0)]
                fillers = [
                    cell for cell in population
                    if cell != (3, 0)
                ]
                return (fixed + fillers)[:k]

            def choice(
                    self, choices: tuple[int, ...] | tuple[str, ...]
            ) -> int | str:
                if choices == (2, 3, 4):
                    return next(self.monster_healths)
                return choices[0]

            @staticmethod
            def random() -> float:
                return 1.0

            @staticmethod
            def randint(minimum: int, _maximum: int) -> int:
                return minimum

        rng = FatalTreasureRng()
        commands = ["d"] + ["1"] * 4 + ["d"] + ["1"] * 2 + [
            "d", "1", "q"
        ]
        output = StringIO()
        with (
            patch.object(a_maze_ing.random, "Random", return_value=rng),
            patch.object(terminal_screens, "render", return_value="maze"),
            patch.object(terminal_screens, "show_level_art"),
            patch.object(terminal_screens, "show_monster_art"),
            patch.object(terminal_screens, "show_treasure_art"),
            patch.object(terminal_screens, "read_key",
                         side_effect=lambda _prompt="": commands.pop(0)),
            redirect_stdout(output),
        ):
            a_maze_ing.play_adventure(
                [[0] * 5 for _ in range(5)],
                (0, 0), (4, 4), set(), 44, seed=3
            )

        self.assertIn("Le labyrinthe vous a vaincu", output.getvalue())
        self.assertEqual(commands, [])

    def test_battle_attacks_have_distinct_costs_and_damage(self) -> None:
        self.assertEqual(len(ATTACK_MOVES), 4)
        self.assertEqual(
            [cost for _, cost in ATTACK_MOVES], [2, 4, 5, 7]
        )
        ranges = ((1, 2), (3, 5), (2, 6), (2, 8))
        for attack, (minimum, maximum) in enumerate(ranges, 1):
            damage = roll_attack_damage(random.Random(attack), attack)
            self.assertGreaterEqual(damage, minimum)
            self.assertLessEqual(damage, maximum)
            boosted = roll_attack_damage(
                random.Random(attack), attack, weapon_bonus=2
            )
            self.assertEqual(boosted, damage + 2)

        self.assertEqual(mitigate_damage(3, 2), 1)
        self.assertEqual(mitigate_damage(1, 2), 1)

    def test_playable_classes_have_distinct_starting_loadouts(self) -> None:
        self.assertEqual(len(PLAYABLE_CLASSES), 5)
        self.assertEqual(len({character_class.key
                              for character_class in PLAYABLE_CLASSES}), 5)
        self.assertEqual(
            get_character_class("sentinelle").max_health, 7
        )
        self.assertEqual(get_character_class("duelliste").weapon_damage, 1)
        self.assertEqual(get_character_class("ranger").bombs, 2)
        self.assertEqual(get_character_class("alchimiste").potions, 2)
        with self.assertRaises(ValueError):
            get_character_class("unknown")

    def test_meta_rewards_are_once_per_claim_and_unlock_starting_bonuses(
            self) -> None:
        meta = validate_meta_progress(META_DEFAULTS)
        meta, discovered = record_monster_discovery(meta, "crypt_rat")
        self.assertTrue(discovered)
        meta, discovered = record_monster_discovery(meta, "crypt_rat")
        self.assertFalse(discovered)
        self.assertEqual(meta["bestiary"], ["crypt_rat"])
        meta, reward = award_boss_progress(meta, 1, "seed-1:1")
        self.assertEqual(reward, 1)
        self.assertEqual(meta["shards"], 1)
        self.assertIn("first_boss", meta["achievements"])

        duplicate, duplicate_reward = award_boss_progress(
            meta, 1, "seed-1:1"
        )
        self.assertEqual(duplicate_reward, 0)
        self.assertEqual(duplicate["shards"], 1)
        meta, _ = award_boss_progress(meta, 4, "seed-1:4")
        self.assertIn("reach_floor_5", meta["achievements"])
        meta, _ = award_boss_progress(meta, 9, "seed-1:9")
        self.assertIn("reach_floor_10", meta["achievements"])

        meta["shards"] = 20
        meta = purchase_upgrade(meta, "veteran_vitality")
        meta = purchase_upgrade(meta, "field_rations")
        meta = purchase_upgrade(meta, "powder_pouch")
        meta = purchase_class_unlock(meta, "occultiste")
        self.assertEqual(
            starting_bonuses(meta),
            {"health": 1, "potions": 1, "bombs": 1},
        )
        self.assertIn("occultiste", meta["unlocked_classes"])
        self.assertEqual(meta["shards"], 2)

        with self.assertRaises(ValueError):
            purchase_upgrade(meta, "veteran_vitality")
        with self.assertRaises(ValueError):
            purchase_class_unlock(meta, "occultiste")
        with self.assertRaises(ValueError):
            purchase_class_unlock(validate_meta_progress(META_DEFAULTS),
                                  "occultiste")

    def test_story_completion_unlocks_nightmare_once(self) -> None:
        meta = validate_meta_progress(META_DEFAULTS)
        meta, reward = award_story_completion(meta)
        self.assertEqual(reward, 5)
        self.assertIn("story_complete", meta["achievements"])
        self.assertIn("nightmare", meta["unlocked_modes"])
        meta, duplicate_reward = award_story_completion(meta)
        self.assertEqual(duplicate_reward, 0)
        self.assertEqual(meta["shards"], 5)

    def test_mode_rules_cover_daily_story_nightmare_and_exploration(
            self) -> None:
        self.assertEqual(daily_seed(date(2026, 2, 3)), 20260203)
        self.assertEqual(MODES["story"].floor_limit, 5)
        self.assertEqual(MODES["exploration"].floor_limit, 3)
        self.assertEqual(difficulty_level("nightmare", 2), 4)
        self.assertEqual(difficulty_level("endless", 2), 2)
        self.assertEqual(floor_population("story", 5, 100), (20, 6))
        self.assertGreater(
            floor_population("nightmare", 1, 100)[0],
            floor_population("endless", 1, 100)[0],
        )
        self.assertLess(
            floor_population("exploration", 1, 100)[0],
            floor_population("endless", 1, 100)[0],
        )
        self.assertGreater(
            floor_population("exploration", 1, 100)[1],
            floor_population("endless", 1, 100)[1],
        )
        with self.assertRaises(ValueError):
            difficulty_level("unknown", 1)

    def test_unlocked_occultist_has_a_valid_skill_tree(self) -> None:
        self.assertEqual(
            get_character_class("occultiste").weapon_damage, 1
        )
        self.assertEqual(
            [skill.key for skill in available_skills(
                "occultiste", {}, 2, 1
            )],
            ["lame-rituelle", "pacte-sanglant"],
        )

    def test_run_experience_levels_up_and_grants_skill_points(self) -> None:
        self.assertEqual(experience_to_next_level(1), 100)
        self.assertEqual(experience_to_next_level(3), 154)
        self.assertEqual(award_experience(1, 0, 99), (1, 99, 0))
        self.assertEqual(award_experience(1, 90, 20), (2, 10, 1))
        self.assertEqual(award_experience(1, 0, 350), (3, 126, 2))
        self.assertEqual(enemy_experience(10, 3), 14)
        self.assertEqual(enemy_experience(10, 3, rare=True), 24)
        self.assertEqual(boss_experience(2), 150)
        with self.assertRaises(ValueError):
            award_experience(1, -1, 10)

    def test_level_up_choices_and_conditional_build_synergies(self) -> None:
        offers = roll_upgrade_choices(
            random.Random(17), 1, 1, {}
        )
        self.assertEqual(len(offers), 3)
        self.assertEqual(len({offer.key for offer in offers}), 3)
        self.assertTrue(all(offer.rarity == "common" for offer in offers))

        ranks: dict[str, int] = {}
        for key in ("vitality", "vitality", "bulwark", "bulwark"):
            ranks = apply_upgrade(ranks, key)
        ranks = apply_upgrade(ranks, "warding_rune")
        synergies = unlocked_synergies(ranks)
        self.assertIn("iron_citadel", synergies)
        effects = build_effects(ranks, synergies)
        self.assertEqual(effects["max_health"], 2)
        self.assertEqual(effects["armor"], 2)
        self.assertEqual(effects["first_hit_ward"], 2)
        self.assertEqual(
            run_attack_bonus({
                "damage_bonus": 1.0,
                "elemental_bonus": 2.0,
                "magic_damage_bonus": 3.0,
                "low_health_damage": 4.0,
                "boss_damage_bonus": 5.0,
            }, "fire", 3, 10, is_skill=True, is_boss=True),
            15,
        )

        with self.assertRaises(ValueError):
            apply_upgrade(ranks, "missing")

    def test_skill_tree_requires_level_points_and_prerequisites(self) -> None:
        self.assertEqual(available_skills("sentinelle", {}, 1, 0), ())
        with self.assertRaises(ValueError):
            unlock_skill("sentinelle", {}, 1, 0, "vitalite")

        ranks, points, skill = unlock_skill(
            "sentinelle", {}, 2, 1, "peau-de-fer"
        )
        self.assertEqual((ranks, points), ({"peau-de-fer": 1}, 0))
        self.assertEqual((skill.stat, skill.amount), ("armor", 1))
        stats = apply_skill_effect({
            "health": 4,
            "max_health": 5,
            "armor": 1,
            "weapon_damage": 0,
            "potions": 1,
            "bombs": 1,
        }, skill)
        self.assertEqual(stats["armor"], 2)
        with self.assertRaises(ValueError):
            unlock_skill("sentinelle", ranks, 3, 0, "coup-de-bouclier")

        ranks, points, _ = unlock_skill(
            "sentinelle", ranks, 3, 1, "coup-de-bouclier"
        )
        self.assertEqual(ranks["coup-de-bouclier"], 1)
        self.assertEqual(points, 0)

    def test_level_up_increases_max_health_and_restores_health(self) -> None:
        stats = apply_character_level_up(
            {"health": 4, "max_health": 5}, levels_gained=2
        )
        self.assertEqual(stats, {"health": 6, "max_health": 7})

    def test_combat_status_effects_tick_and_expire_deterministically(
            self) -> None:
        initial: dict[str, StatusEffect] = {}
        poisoned = apply_status_effect(
            initial, StatusEffect("poison", "Poison", 2, 1)
        )
        self.assertEqual(initial, {})

        health, poisoned, events = tick_status_effects(poisoned, 4)
        self.assertEqual(health, 3)
        self.assertEqual(events, ["Poison: -1 PV."])
        self.assertEqual(poisoned["poison"].turns_remaining, 1)

        health, remaining, events = tick_status_effects(poisoned, health)
        self.assertEqual(health, 2)
        self.assertEqual(events, ["Poison: -1 PV."])
        self.assertEqual(remaining, {})

    def test_combat_affinities_skills_and_action_block_are_resolved(
            self) -> None:
        self.assertEqual(damage_multiplier("fire", "nature"), 2.0)
        self.assertEqual(damage_multiplier("nature", "earth"), 2.0)
        self.assertEqual(damage_multiplier("arcane", "shadow"), 2.0)
        self.assertEqual(damage_multiplier("water", "fire"), 2.0)
        self.assertEqual(damage_multiplier("fire", "fire"), 0.5)
        super_effective = resolve_damage(
            random.Random(1), 4, 4, "fire", "nature"
        )
        self.assertEqual(super_effective.damage, 8)
        self.assertEqual(super_effective.feedback, "Super efficace !")
        critical = resolve_damage(
            random.Random(1), 4, 4, "neutral", "neutral",
            critical_chance=1.0,
        )
        self.assertEqual(critical.damage, 6)
        self.assertEqual(critical.feedback, "Coup critique !")
        empowered_critical = resolve_damage(
            random.Random(1), 4, 4, "neutral", "neutral",
            critical_chance=1.0, critical_multiplier=2.0,
        )
        self.assertEqual(empowered_critical.damage, 8)

        self.assertIsNone(
            available_combat_skill("arcaniste", 2, {})
        )
        unlocked = available_combat_skill(
            "arcaniste", 2, {"conduit-runique": 1}
        )
        if unlocked is None:
            self.fail("Expected the unlocked class skill")
        self.assertEqual(unlocked.key, "eclat-runique")

        stunned = apply_status_effect(
            {}, create_status_effect("stun", turns=1)
        )
        remaining, blocked, events = consume_action_block(stunned)
        self.assertTrue(blocked)
        self.assertEqual(events, ["Etourdi: l'ennemi perd son tour."])
        self.assertEqual(remaining, {})
        remaining, blocked, events = consume_action_block(remaining)
        self.assertFalse(blocked)
        self.assertEqual(events, [])

    def test_first_hit_wards_consume_each_stacked_charge_once(self) -> None:
        charges, warded = consume_first_hit_ward(2)
        self.assertEqual((charges, warded), (1, True))
        charges, warded = consume_first_hit_ward(charges)
        self.assertEqual((charges, warded), (0, True))
        self.assertEqual(consume_first_hit_ward(charges), (0, False))
        with self.assertRaises(ValueError):
            consume_first_hit_ward(-1)

    def test_graphical_combat_uses_unlocked_class_skill(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = game_pygame.time.Clock()
            monster = SimpleNamespace(
                name="CIBLE", key="cible", rare=False, credit_bonus=0,
                affinity="neutral",
                roll_health=Mock(return_value=1),
            )
            event_log: list[str] = []
            battle_buttons = [
                game_pygame.Rect(20 + index * 100, 80, 80, 40)
                for index in range(4)
            ]
            skill_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": battle_buttons[2].center, "button": 1},
            )
            with (
                patch.object(combat_scene, "monster_for_encounter",
                             return_value=monster),
                patch.object(combat_scene, "map_monster_sprite",
                             return_value=None),
                patch.object(combat_scene, "draw_graphical_maze"),
                patch.object(a_maze_ing.GAME_UI, "draw_battle_scene",
                             return_value=battle_buttons),
                patch.object(a_maze_ing.AUDIO, "play_event"),
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             return_value=skill_click),
            ):
                result = a_maze_ing.run_graphical_combat(
                    screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                    1, 5, 5, 1, 1, 0, random.Random(1), clock, event_log,
                    set(), 0.0, character_class_id="arcaniste",
                    character_level=2,
                    skill_ranks={"conduit-runique": 1},
                )
            self.assertEqual(result[-1], "won")
            self.assertTrue(any("ECLAT RUNIQUE" in line for line in event_log))
        finally:
            game_pygame.quit()

    def test_graphical_combat_guard_reduces_the_next_enemy_hit(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = game_pygame.time.Clock()
            monster = SimpleNamespace(
                name="CIBLE", key="cible", rare=False, credit_bonus=0,
                affinity="neutral",
                roll_health=Mock(return_value=10),
            )
            event_log: list[str] = []
            battle_buttons = [
                game_pygame.Rect(20 + index * 100, 80, 80, 40)
                for index in range(4)
            ]
            tactics_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": battle_buttons[3].center, "button": 1},
            )
            rng = Mock()
            rng.randint.return_value = 2
            rng.random.side_effect = [0.99, 0.1]
            with (
                patch.object(combat_scene, "monster_for_encounter",
                             return_value=monster),
                patch.object(combat_scene, "map_monster_sprite",
                             return_value=None),
                patch.object(combat_scene, "draw_graphical_maze"),
                patch.object(a_maze_ing.GAME_UI, "draw_battle_scene",
                             return_value=battle_buttons),
                patch.object(battle_screens, "draw_action_menu",
                             side_effect=["7", "3"]),
                patch.object(a_maze_ing.AUDIO, "play_event"),
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             side_effect=[tactics_click, tactics_click]),
            ):
                result = a_maze_ing.run_graphical_combat(
                    screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                    1, 5, 5, 1, 1, 0, rng, clock, event_log, set(), 0.0,
                )
            self.assertEqual(result[1], 4)
            self.assertEqual(result[-1], "fled")
            self.assertTrue(any(
                "Monstre: -1 PV (garde)" in line for line in event_log
            ))
        finally:
            game_pygame.quit()

    def test_graphical_combat_preserves_potion_at_full_health(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = game_pygame.time.Clock()
            monster = SimpleNamespace(
                name="CIBLE", key="cible", rare=False, credit_bonus=0,
                affinity="neutral",
                roll_health=Mock(return_value=10),
            )
            battle_buttons = [
                game_pygame.Rect(20 + index * 100, 80, 80, 40)
                for index in range(4)
            ]
            items_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": battle_buttons[1].center, "button": 1},
            )
            tactics_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": battle_buttons[3].center, "button": 1},
            )
            event_log: list[str] = []
            rng = Mock()
            rng.random.return_value = 0.1
            with (
                patch.object(combat_scene, "monster_for_encounter",
                             return_value=monster),
                patch.object(combat_scene, "map_monster_sprite",
                             return_value=None),
                patch.object(combat_scene, "draw_graphical_maze"),
                patch.object(a_maze_ing.GAME_UI, "draw_battle_scene",
                             return_value=battle_buttons),
                patch.object(battle_screens, "draw_action_menu",
                             side_effect=["2", "3"]),
                patch.object(a_maze_ing.AUDIO, "play_event"),
                patch.object(game_pygame.display, "flip"),
                patch.object(
                    game_pygame.event, "wait",
                    side_effect=[items_click, tactics_click]
                ),
            ):
                result = a_maze_ing.run_graphical_combat(
                    screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                    1, 5, 5, 1, 1, 0, rng, clock, event_log, set(), 0.0
                )

            self.assertEqual(result[2], 1)
            self.assertEqual(result[-1], "fled")
            self.assertEqual(rng.random.call_count, 1)
            self.assertTrue(any(
                "potion conservee" in line for line in event_log
            ))
        finally:
            game_pygame.quit()

    def test_graphical_combat_run_effect_absorbs_first_enemy_hit(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = game_pygame.time.Clock()
            monster = SimpleNamespace(
                name="CIBLE", key="cible", rare=False, credit_bonus=0,
                affinity="neutral",
                roll_health=Mock(return_value=10),
            )
            event_log: list[str] = []
            battle_buttons = [
                game_pygame.Rect(20 + index * 100, 80, 80, 40)
                for index in range(4)
            ]
            tactics_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": battle_buttons[3].center, "button": 1},
            )
            rng = Mock()
            rng.randint.return_value = 2
            rng.random.return_value = 0.1
            with (
                patch.object(combat_scene, "monster_for_encounter",
                             return_value=monster),
                patch.object(combat_scene, "map_monster_sprite",
                             return_value=None),
                patch.object(combat_scene, "draw_graphical_maze"),
                patch.object(a_maze_ing.GAME_UI, "draw_battle_scene",
                             return_value=battle_buttons),
                patch.object(battle_screens, "draw_action_menu",
                             side_effect=["5", "3"]),
                patch.object(a_maze_ing.AUDIO, "play_event"),
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             side_effect=[tactics_click, tactics_click]),
            ):
                result = a_maze_ing.run_graphical_combat(
                    screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                    1, 5, 5, 1, 1, 0, rng, clock, event_log, set(), 0.0,
                    run_effects={"first_hit_ward": 1.0},
                )
            self.assertEqual(result[1], 5)
            self.assertEqual(result[-1], "fled")
            self.assertTrue(any(
                "coup entierement absorbe" in line
                for line in event_log
            ))
        finally:
            game_pygame.quit()

    def test_graphical_combat_ignores_number_keys(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = game_pygame.time.Clock()
            monster = SimpleNamespace(
                name="CIBLE", key="cible", rare=False, credit_bonus=0,
                affinity="neutral", roll_health=Mock(return_value=20),
            )
            battle_buttons = [
                game_pygame.Rect(20 + index * 100, 80, 80, 40)
                for index in range(4)
            ]
            number_key = game_pygame.event.Event(
                game_pygame.KEYDOWN,
                {"key": game_pygame.K_1, "repeat": False},
            )
            tactics_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": battle_buttons[3].center, "button": 1},
            )
            rng = Mock()
            rng.random.return_value = 0.1
            event_log: list[str] = []
            with (
                patch.object(combat_scene, "monster_for_encounter",
                             return_value=monster),
                patch.object(combat_scene, "map_monster_sprite",
                             return_value=None),
                patch.object(combat_scene, "draw_graphical_maze"),
                patch.object(a_maze_ing.GAME_UI, "draw_battle_scene",
                             return_value=battle_buttons),
                patch.object(battle_screens, "draw_action_menu",
                             return_value="3") as action_menu,
                patch.object(a_maze_ing.AUDIO, "play_event"),
                patch.object(game_pygame.display, "flip"),
                patch.object(
                    game_pygame.event, "wait",
                    side_effect=[number_key, tactics_click],
                ),
            ):
                result = a_maze_ing.run_graphical_combat(
                    screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                    1, 5, 5, 1, 1, 0, rng, clock, event_log, set(), 0.0,
                )

            self.assertEqual(result[-1], "fled")
            action_menu.assert_called_once()
            self.assertFalse(any(
                line.startswith(tuple(name for name, _ in ATTACK_MOVES))
                for line in event_log
            ))
        finally:
            game_pygame.quit()

    def test_enemy_intents_telegraph_every_third_turn(self) -> None:
        self.assertEqual(enemy_intent_for_turn(1).name, "FRAPPE RAPIDE")
        heavy = enemy_intent_for_turn(3)
        self.assertEqual(heavy.name, "CHARGE TELEGRAPHIEE")
        self.assertEqual((heavy.minimum_damage, heavy.maximum_damage), (2, 3))
        boss_heavy = enemy_intent_for_turn(3, is_boss=True, floor=10)
        self.assertEqual(boss_heavy.maximum_damage, 4)
        with self.assertRaises(ValueError):
            enemy_intent_for_turn(0)

    def test_weapon_traits_resolve_poison_siphon_and_focus(self) -> None:
        health, energy, effects, events = resolve_weapon_trait(
            "venom", 3, random.Random(1), 5, 8, 7, 10, {}
        )
        self.assertEqual((health, energy), (5, 7))
        self.assertEqual(effects["poison"].turns_remaining, 2)
        self.assertEqual(events, ["Venin: poison applique pour 2 tours."])

        health, energy, effects, events = resolve_weapon_trait(
            "siphon", 3, random.Random(1), 4, 8, 7, 10, {}
        )
        self.assertEqual(health, 5)
        self.assertEqual(events, ["Siphon: +1 PV."])
        self.assertEqual(effects, {})

        health, energy, _, events = resolve_weapon_trait(
            "focus", 3, random.Random(1), 5, 8, 9, 10, {}
        )
        self.assertEqual((health, energy), (5, 10))
        self.assertEqual(events, ["Focus: +1 EN."])

        _, _, effects, events = resolve_weapon_trait(
            "venom", 3, random.Random(1), 5, 8, 7, 10, {},
            enemy_alive=False
        )
        self.assertEqual(effects, {})
        self.assertEqual(events, [])

    def test_monster_families_include_reproducible_rare_rewards(self) -> None:
        common = monster_for_encounter(
            random.Random(12), "catacombs", 1, rare_chance=0
        )
        rare = monster_for_encounter(
            random.Random(12), "catacombs", 4, rare_chance=1
        )
        self.assertFalse(common.rare)
        self.assertTrue(rare.rare)
        self.assertEqual(rare.credit_bonus, 4)
        self.assertGreaterEqual(
            rare.roll_health(random.Random(3), 4), rare.minimum_health
        )
        self.assertEqual(
            monster_for_encounter(
                random.Random(12), "catacombs", 4, rare_chance=1
            ),
            rare
        )
        monster = MONSTERS[0]
        self.assertEqual(
            monster.roll_health(random.Random(3), 12)
            - monster.roll_health(random.Random(3), 1),
            6,
        )
        self.assertGreaterEqual(len(MONSTERS), 100)
        self.assertEqual(
            len({monster.key for monster in MONSTERS}), len(MONSTERS)
        )
        self.assertEqual(
            {monster.biome for monster in MONSTERS},
            {biome.key for biome in BIOMES},
        )

    def test_json_monster_registry_validates_fields_and_duplicate_ids(
            self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "monsters.json"
            path.write_text(
                '[{"key":"wolf","name":"Wolf","biome":"forest"}]',
                encoding="utf-8",
            )
            with self.assertRaises(ContentValidationError):
                load_json_registry(
                    path, ("key", "name", "biome", "health"),
                )
            path.write_text(
                '[{"key":"wolf","name":"Wolf"},'
                '{"key":"wolf","name":"Other"}]',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                    ContentValidationError, "duplicate key"):
                load_json_registry(path, ("key", "name"))
            path.write_text(
                '[{"key":"wolf","name":"Wolf","health":true}]',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                    ContentValidationError, "field health"):
                load_json_registry(
                    path, ("key", "name", "health"),
                    field_types={"health": int},
                )
        with self.assertRaises(ValueError):
            monster_for_encounter(random.Random(1), "unknown", 1)

    def test_biome_bosses_telegraph_multiple_health_phases(self) -> None:
        self.assertEqual(len(BOSSES), len(BIOMES))
        boss = boss_for_biome("catacombs", 4)
        self.assertEqual(boss_phase_for_health(boss, 80, 100).key, "veil")
        self.assertEqual(
            boss_phase_for_health(boss, 50, 100).key, "unbound"
        )
        final_phase = boss_phase_for_health(boss, 20, 100)
        self.assertEqual(final_phase.key, "despair")
        self.assertEqual(boss_health_for_floor(boss, 1), 11)
        self.assertEqual(boss_health_for_floor(boss, 5), 23)
        intent = apply_boss_phase(
            EnemyIntent("CHARGE", 2, 4, 0.2), final_phase
        )
        self.assertEqual(intent.maximum_damage, 6)
        self.assertAlmostEqual(intent.poison_chance, 0.3)
        self.assertIn(final_phase.name, intent.name)
        with self.assertRaises(ValueError):
            boss_for_biome("unknown", 1)

    def test_json_boss_phases_validate_nested_definitions(self) -> None:
        valid = [{
            "key": "veil",
            "name": "VOILE",
            "health_threshold": 1.0,
            "damage_bonus": 0,
            "poison_bonus": 0.0,
        }]
        phases = load_boss_phases(valid, "test_boss")
        self.assertEqual(len(phases), 1)
        self.assertEqual(phases[0].key, "veil")

        duplicate = [valid[0], dict(valid[0])]
        with self.assertRaises(ContentValidationError):
            load_boss_phases(duplicate, "test_boss")
        invalid_threshold = [dict(valid[0], health_threshold=1.5)]
        with self.assertRaises(ContentValidationError):
            load_boss_phases(invalid_threshold, "test_boss")

    def test_graphical_class_picker_returns_selected_class(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        clock = Mock()
        clock.get_time.return_value = 0
        key_event = SimpleNamespace(
            type=game_pygame.KEYDOWN, key=game_pygame.K_3
        )
        with (
            patch.object(a_maze_ing.GAME_UI, "draw_class_selector"),
            patch.object(game_pygame.display, "flip"),
            patch.object(game_pygame.event, "get", return_value=[key_event]),
        ):
            selected = choose_graphical_class(Mock(), clock)

        self.assertEqual(selected, "arcaniste")

    def test_graphical_class_picker_includes_permanently_unlocked_class(
            self) -> None:
        meta = validate_meta_progress({
            "shards": 0,
            "unlocked_classes": ["occultiste"],
        })
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        clock = Mock()
        clock.get_time.return_value = 0
        key_event = SimpleNamespace(
            type=game_pygame.KEYDOWN, key=game_pygame.K_6
        )
        with (
            patch.object(a_maze_ing.GAME_UI, "draw_class_selector"),
            patch.object(game_pygame.display, "flip"),
            patch.object(game_pygame.event, "get", return_value=[key_event]),
        ):
            selected = choose_graphical_class(Mock(), clock, meta)

        self.assertEqual(selected, "occultiste")

    def test_graphical_class_picker_navigates_the_card_grid(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        clock = Mock()
        clock.get_time.return_value = 0
        down = SimpleNamespace(
            type=game_pygame.KEYDOWN, key=game_pygame.K_DOWN
        )
        enter = SimpleNamespace(
            type=game_pygame.KEYDOWN, key=game_pygame.K_RETURN
        )
        with (
            patch.object(
                a_maze_ing.GAME_UI, "draw_class_selector"
            ) as draw_selector,
            patch.object(game_pygame.display, "flip"),
            patch.object(
                game_pygame.event, "get", side_effect=[[down], [enter]]
            ),
        ):
            selected = choose_graphical_class(Mock(), clock)

        self.assertEqual(selected, PLAYABLE_CLASSES[2].key)
        self.assertEqual(
            [call.args[2] for call in draw_selector.call_args_list],
            [0, 2],
        )

    def test_action_menu_arrow_navigation_activates_focused_option(
            self) -> None:
        down = SimpleNamespace(
            type=game_pygame.KEYDOWN, key=game_pygame.K_DOWN
        )
        enter = SimpleNamespace(
            type=game_pygame.KEYDOWN, key=game_pygame.K_RETURN
        )
        clock = Mock()
        clock.get_time.return_value = 0
        screen = Mock()
        screen.get_size.return_value = (800, 720)
        with patch.object(
                game_pygame.event, "get", side_effect=[[down], [enter]]):
            with patch.object(game_pygame.display, "flip"):
                with patch.object(game_pygame.mouse, "get_pos",
                                  return_value=(0, 0)):
                    with patch.object(
                            a_maze_ing.GAME_UI, "draw_menu_background"):
                        with patch.object(
                                a_maze_ing.GAME_UI, "draw_panel"):
                            with patch.object(
                                    a_maze_ing.GAME_UI, "draw_button"):
                                with patch.object(
                                        battle_screens, "draw_text"):
                                    selected = a_maze_ing.draw_action_menu(
                                        screen, clock, "TEST", "NAVIGATION",
                                        [("FIRST", "first"),
                                         ("SECOND", "second")]
                                    )

        self.assertEqual(selected, "second")

    def test_illustrated_event_menu_keeps_keyboard_and_mouse_choices(
            self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = Mock()
            clock.get_time.return_value = 0
            buttons = [
                game_pygame.Rect(100, 500, 300, 54),
                game_pygame.Rect(400, 500, 300, 54),
            ]
            down = game_pygame.event.Event(
                game_pygame.KEYDOWN, key=game_pygame.K_DOWN
            )
            enter = game_pygame.event.Event(
                game_pygame.KEYDOWN, key=game_pygame.K_RETURN
            )
            with (
                patch.object(game_pygame.event, "get",
                             side_effect=[[down], [enter]]),
                patch.object(game_pygame.display, "flip"),
                patch.object(a_maze_ing.GAME_UI, "draw_event_scene",
                             return_value=buttons) as draw_scene,
            ):
                keyboard_choice = a_maze_ing.draw_action_menu(
                    screen, clock, "LE SANCTUAIRE", "Une lueur ancienne.",
                    [("APPROCHER", "accept"), ("PARTIR", "decline")],
                    event_key="shrine",
                )

            self.assertEqual(keyboard_choice, "decline")
            self.assertEqual(
                draw_scene.call_args.args[2], "shrine"
            )

            click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONUP,
                {"pos": buttons[0].center, "button": 1},
            )
            with (
                patch.object(game_pygame.event, "get", return_value=[click]),
                patch.object(game_pygame.display, "flip"),
                patch.object(a_maze_ing.GAME_UI, "draw_event_scene",
                             return_value=buttons),
            ):
                mouse_choice = a_maze_ing.draw_action_menu(
                    screen, clock, "LE SANCTUAIRE", "Une lueur ancienne.",
                    [("APPROCHER", "accept"), ("PARTIR", "decline")],
                    event_key="shrine",
                )
            self.assertEqual(mouse_choice, "accept")
        finally:
            game_pygame.quit()

    def test_action_menu_can_activate_on_mouse_press(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = Mock()
            clock.get_time.return_value = 0
            draw_button = Mock()
            event_calls = [0]

            def click_first_button() -> list[Any]:
                event_calls[0] += 1
                if event_calls[0] > 1:
                    raise AssertionError(
                        "The mouse press did not activate the menu option."
                    )
                button = draw_button.call_args_list[0].args[1]
                return [game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONDOWN,
                    {"pos": button.center, "button": 1},
                )]

            with (
                patch.object(game_pygame.event, "get",
                             side_effect=click_first_button),
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.mouse, "get_pos",
                             return_value=(0, 0)),
                patch.object(a_maze_ing.GAME_UI, "draw_menu_background"),
                patch.object(a_maze_ing.GAME_UI, "draw_panel"),
                patch.object(a_maze_ing.GAME_UI, "draw_button",
                             draw_button),
                patch.object(battle_screens, "draw_text"),
            ):
                selected = a_maze_ing.draw_action_menu(
                    screen, clock, "TACTIQUE", "CHOIX RAPIDE",
                    [("FUITE", "flee"), ("GARDE", "guard")],
                    escape_action="cancel", activate_on_press=True,
                )

            self.assertEqual(selected, "flee")
            clock.tick.assert_called_once_with(60)
        finally:
            game_pygame.quit()

    def test_battle_submenus_enable_press_to_activate(self) -> None:
        with patch.object(
                battle_screens, "draw_action_menu", return_value="3"
        ) as draw_menu:
            selected = a_maze_ing.choose_battle_command(
                Mock(), Mock(), 4, False, 1, 1, 0
            )

        self.assertEqual(selected, "3")
        self.assertTrue(draw_menu.call_args.kwargs["activate_on_press"])

    def test_ui_component_helpers_are_deterministic(self) -> None:
        choices = (
            ActionChoice("one", "One", True),
            ActionChoice("disabled", "Disabled", False),
            ActionChoice("three", "Three", True),
        )
        self.assertEqual(next_focused_index(choices, 0, 1), 2)
        self.assertEqual(next_focused_index(choices, 2, 1), 0)
        self.assertGreater(ease_out_cubic(0.5), 0.5)
        self.assertEqual(damage_flash_alpha(1.0), 0)
        tooltip = Tooltip("Potion", "Restaure trois points de vie")
        self.assertIn("Restaure", tooltip.wrapped_lines(12)[0])

    def test_event_scene_renders_catalogued_sprite_and_choice_buttons(
            self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            ui = a_maze_ing.GothicUI()
            options = [("OUVRIR LA BOUTIQUE", "trade"), ("PARTIR", "decline")]
            with patch.object(
                    ui, "blit_sprite", wraps=ui.blit_sprite
                    ) as draw_sprite:
                buttons = ui.draw_event_scene(
                    screen, screen.copy(), "traveler",
                    "UN MARCHAND ERRANT",
                    "Une silhouette emerge des brumes.",
                    options, 1 / 60
                )

            self.assertEqual(len(buttons), len(options))
            self.assertTrue(all(
                screen.get_rect().contains(button) for button in buttons
            ))
            self.assertTrue(any(
                call.args[1] == DUNGEON_EVENT_SPRITES["traveler"]
                for call in draw_sprite.call_args_list
            ))
        finally:
            game_pygame.quit()

    def test_ui_buttons_use_distinct_design_system_states(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((140, 52))
            ui = a_maze_ing.GothicUI()
            rect = game_pygame.Rect(8, 6, 124, 40)
            samples = {}
            for state, options in (
                    ("normal", {}),
                    ("hovered", {"hovered": True}),
                    ("active", {"active": True}),
                    ("disabled", {"disabled": True})):
                screen.fill(a_maze_ing.PALETTE["void"])
                with (
                    patch.object(ui, "draw_asset_frame"),
                    patch.object(ui, "text"),
                ):
                    ui.draw_button(screen, rect, "TEST", **options)
                samples[state] = screen.get_at(rect.center)[:3]

            self.assertEqual(
                samples["normal"], a_maze_ing.PALETTE["charcoal"]
            )
            self.assertEqual(
                samples["hovered"], a_maze_ing.PALETTE["stone"]
            )
            self.assertEqual(
                samples["active"], a_maze_ing.PALETTE["leather"]
            )
            self.assertNotEqual(samples["hovered"], samples["active"])
            self.assertEqual(
                samples["disabled"], a_maze_ing.PALETTE["disabled"]
            )
        finally:
            game_pygame.quit()

    def test_meta_menu_persists_purchased_starting_bonus(self) -> None:
        meta = validate_meta_progress({"shards": 4})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meta.json"
            with patch.object(app_services, "META_PROFILE_PATH", path):
                with patch.object(
                        menu_screens, "draw_action_menu",
                        side_effect=["veteran_vitality", "back"]):
                    a_maze_ing.show_meta_progression_menu(
                        Mock(), Mock(), meta
                    )

            self.assertIn("veteran_vitality", meta["unlocked_upgrades"])
            self.assertEqual(load_meta_progress_record(path), meta)

    def test_graphical_skill_picker_shows_only_available_class_skills(
            self) -> None:
        with patch.object(
                menu_screens, "draw_action_menu",
                return_value="peau-de-fer"
        ) as menu:
            selected = choose_graphical_skill(
                Mock(), Mock(), "sentinelle", 2, 0, {}, 1
            )

        self.assertEqual(selected, "peau-de-fer")
        options = menu.call_args.args[4]
        self.assertEqual([action for _, action in options], [
            "vitalite", "peau-de-fer", "back"
        ])

    def test_chest_equipment_upgrades_and_scales_by_floor(self) -> None:
        armor_drop = roll_chest_equipment(random.Random(1), 1)
        advanced_drop = roll_chest_equipment(random.Random(2), 4)
        self.assertIn(armor_drop[0], ("armor", "weapon"))
        self.assertEqual(armor_drop[2], 1)
        self.assertIn(advanced_drop[0], ("armor", "weapon"))
        self.assertEqual(advanced_drop[2], 2)

        armor, armor_name, weapon, weapon_name, result = equip_chest_gear(
            "armor", armor_drop[1], 1, 0, "AUCUNE", 0, "AUCUNE"
        )
        self.assertEqual((armor, armor_name), (1, armor_drop[1]))
        self.assertEqual((weapon, weapon_name), (0, "AUCUNE"))
        self.assertIn("Equipe", result)

        better_armor = equip_chest_gear(
            "armor", "COTTE DE CUIR", 1, 2, "ARMURE DES VEILLEURS",
            1, "DAGUE DE FER"
        )
        self.assertEqual(better_armor[:4], (
            2, "ARMURE DES VEILLEURS", 1, "DAGUE DE FER"
        ))
        self.assertIn("meilleure", better_armor[4])

    def test_equipment_rarity_slots_and_comparison(self) -> None:
        common = roll_equipment(random.Random(1), 1)
        rare = roll_equipment(random.Random(2), 4)
        advanced = roll_equipment(random.Random(7), 7)
        self.assertEqual(common.rarity, COMMON)
        self.assertEqual(common.stat_value, 1)
        self.assertEqual(rare.rarity, RARE)
        self.assertEqual(rare.stat_value, 2)
        self.assertIn(advanced.rarity, (RARE, EPIC))
        self.assertEqual(
            advanced, roll_equipment(random.Random(7), 7)
        )
        self.assertEqual(advanced.rarity, roll_rarity(random.Random(7), 7))
        self.assertIn(
            advanced.effect,
            {"armor": {"ward", "thorns", "regeneration"},
             "weapon": {"venom", "siphon", "focus"}}[advanced.slot],
        )

        weaker_armor = EquipmentItem(
            "armor_common", "COTTE DE CUIR", "armor", COMMON, 1
        )
        current = EquipmentLoadout(2, "ARMURE DES VEILLEURS", 1, "DAGUE")
        kept = equip_item(current, weaker_armor)
        self.assertFalse(kept.equipped)
        self.assertEqual(kept.loadout, current)
        self.assertIn("meilleure", kept.message)
        chosen = equip_item(current, weaker_armor, force=True)
        self.assertTrue(chosen.equipped)
        self.assertEqual(chosen.loadout.armor, 1)

        better_weapon = EquipmentItem(
            "weapon_rare", "LAME DES ANCIENS", "weapon", RARE, 2
        )
        upgraded = equip_item(current, better_weapon)
        self.assertTrue(upgraded.equipped)
        self.assertEqual(upgraded.loadout.armor, 2)
        self.assertEqual(upgraded.loadout.weapon_damage, 2)
        self.assertIn("[RARE]", upgraded.loadout.weapon_name)
        equipped = equip_chest_item(rare, 0, "AUCUNE", 0, "AUCUNE")
        self.assertEqual(equipped[2], 2)
        self.assertIn("[RARE]", equipped[3])
        self.assertIn(rare.effect, ("venom", "siphon", "focus"))

    def test_equipment_traits_and_matching_sets_are_resolved(self) -> None:
        armor_item = next(
            item for item in EQUIPMENT_DATA
            if item["slot"] == "armor" and item["set_key"] == "brume"
        )
        weapon_item = next(
            item for item in EQUIPMENT_DATA
            if item["slot"] == "weapon" and item["set_key"] == "brume"
        )
        self.assertEqual(
            equipment_effect_for_name(armor_item["name"])[0],
            armor_item["effect"],
        )
        self.assertTrue(equipment_effect_label(armor_item["name"]))
        self.assertEqual(
            equipment_set_for_name(armor_item["name"]),
            equipment_set_for_name(weapon_item["name"]),
        )
        self.assertEqual(armor_item["set_key"], "brume")
        self.assertEqual(equipment_set_for_name("AUCUNE"), "")
        self.assertEqual(regeneration_interval("regeneration", 1), 7)
        self.assertEqual(regeneration_interval("regeneration", 3), 3)
        self.assertEqual(enemy_poison_chance(0.25, "ward", 2), 0.15)
        self.assertEqual(enemy_poison_chance(0.25, "none", 0), 0.25)
        self.assertEqual(reflected_damage("thorns", 3, 2), 2)
        self.assertEqual(reflected_damage("none", 0, 2), 0)

    def test_json_equipment_names_cover_all_slots_and_tiers(self) -> None:
        for slot in ("armor", "weapon"):
            for rarity_power in (1, 2, 3):
                self.assertIn((slot, rarity_power), GEAR_NAMES)
                self.assertTrue(GEAR_NAMES[(slot, rarity_power)])
                self.assertGreater(
                    len(EQUIPMENT_BY_TIER[(slot, rarity_power)]), 1
                )
        self.assertGreaterEqual(len(EQUIPMENT_DATA), 100)
        self.assertEqual(
            len({item["key"] for item in EQUIPMENT_DATA}),
            len(EQUIPMENT_DATA),
        )
        self.assertTrue(all(
            item["effect"] and type(item["effect_power"]) is int
            for item in EQUIPMENT_DATA
        ))

    def test_inventory_consumables_are_bounded_and_validated(self) -> None:
        inventory = Inventory(4, 5)
        self.assertEqual(inventory.add_potions().potions, 5)
        self.assertEqual(inventory.add_bombs().bombs, 5)
        self.assertEqual(inventory.consume_potion().potions, 3)
        self.assertEqual(inventory.consume_bomb().bombs, 4)
        with self.assertRaises(ValueError):
            Inventory().consume_potion()
        with self.assertRaises(ValueError):
            Inventory(potions=-1)

    def test_equipping_backpack_item_swaps_old_slot_into_bag(self) -> None:
        new_armor = EquipmentItem(
            "armor_rare", "CUIRASSE DES BRUMES", "armor",
            RARE, 2, "ward", 1, "brume"
        )
        result = equip_backpack_item(
            0, 1, "ARMURE ANCIENNE", 1, "LAME ANCIENNE",
            [new_armor]
        )
        self.assertEqual(result[:4], (
            2, "CUIRASSE DES BRUMES [RARE]", 1, "LAME ANCIENNE"
        ))
        self.assertEqual(len(result[4]), 1)
        self.assertEqual(result[4][0].name, "ARMURE ANCIENNE")
        self.assertIn("Equipe", result[5])
        with self.assertRaises(ValueError):
            equip_backpack_item(
                1, 1, "ARMURE ANCIENNE", 1, "LAME ANCIENNE",
                [new_armor]
            )

    def test_equipping_and_unequipping_preserves_armor_bonus(self) -> None:
        new_armor = EquipmentItem(
            "armor_rare", "CUIRASSE DES BRUMES", "armor",
            RARE, 2, "ward", 1, "brume"
        )
        equipped = equip_backpack_item(
            0, 4, "ARMURE ANCIENNE [COMMUN]", 0, "AUCUNE",
            [new_armor], armor_bonus=3
        )
        self.assertEqual(equipped[0], 5)
        self.assertEqual(equipped[4][0].stat_value, 1)

        unequipped = a_maze_ing.unequip_backpack_slot(
            "armor", equipped[0], equipped[1], equipped[2], equipped[3],
            equipped[4], armor_bonus=3
        )
        self.assertEqual(unequipped[0:2], (3, "AUCUNE"))
        self.assertEqual(unequipped[4][-1].stat_value, 2)

    def test_unequipping_backpack_gear_preserves_stats(self) -> None:
        result = a_maze_ing.unequip_backpack_slot(
            "armor", 2, "CUIRASSE [RARE]", 1, "LAME ANCIENNE", []
        )
        self.assertEqual(result[:4], (
            0, "AUCUNE", 1, "LAME ANCIENNE"
        ))
        self.assertEqual(len(result[4]), 1)
        self.assertEqual(result[4][0].slot, "armor")
        self.assertEqual(result[4][0].stat_value, 2)

        full_bag = [result[4][0]] * Inventory().backpack_capacity
        with self.assertRaises(ValueError):
            a_maze_ing.unequip_backpack_slot(
                "armor", 2, "CUIRASSE [RARE]", 1, "LAME ANCIENNE",
                full_bag
            )

    def test_run_state_round_trips_backpack_inventory(self) -> None:
        snapshot = self.active_run_snapshot()
        snapshot["floor_base_size"] = 24
        snapshot["rng"] = random.Random(12)
        item = EquipmentItem(
            "weapon_rare", "LAME DU GARDIEN", "weapon",
            RARE, 2, "focus", 1, "brume"
        )
        snapshot["backpack_items"] = [item]
        state = RunState.from_snapshot(snapshot)
        serialized = state.to_snapshot()

        self.assertEqual(len(serialized["inventory"]["backpack"]), 1)
        restored = RunState.from_snapshot({
            **serialized, "rng": random.Random(12),
        })
        self.assertEqual(restored.backpack_items, (item,))
        self.assertEqual(restored.potions, snapshot["potions"])
        self.assertEqual(restored.bombs, snapshot["bombs"])
        self.assertEqual(restored.credits, snapshot["credits"])
        self.assertEqual(restored.floor_base_size, 24)
        restored_payload = save_manager.restore_run_payload(
            json.loads(json.dumps(serialized))
        )
        self.assertEqual(restored_payload["backpack_items"], [item])
        self.assertEqual(restored_payload["floor_base_size"], 24)
        legacy_payload = save_manager.restore_run_payload(
            json.loads(json.dumps(self.active_run_snapshot()))
        )
        self.assertEqual(legacy_payload["backpack_items"], [])
        self.assertGreaterEqual(legacy_payload["floor_base_size"], 20)

    def test_run_armor_bonuses_round_trip_and_migrate_legacy_saves(
            self) -> None:
        snapshot = self.active_run_snapshot()
        snapshot.update({
            "rng": random.Random(12),
            "armor": 4,
            "armor_name": "CUIRASSE [EPIC]",
            "character_level": 4,
            "skill_points": 3,
            "upgrade_ranks": {"bulwark": 3},
        })
        state = RunState.from_snapshot(snapshot)
        state.equipment_armor = 1
        serialized = state.to_snapshot()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            save_manager.write_save(path, serialized)
            loaded = save_manager.load_save(path)
            self.assertIsNotNone(loaded)
            if loaded is None:
                self.fail("Saved run could not be loaded")
            restored = save_manager.restore_run_payload(loaded.payload)
        self.assertEqual(restored["armor"], 4)
        self.assertEqual(restored["equipment_armor"], 1)

        legacy = json.loads(json.dumps(serialized))
        legacy.pop("equipment_armor")
        legacy["inventory"]["equipment"]["armor"].pop("base_value")
        restored_legacy = save_manager.restore_run_payload(legacy)
        self.assertEqual(restored_legacy["armor"], 4)
        self.assertEqual(restored_legacy["equipment_armor"], 1)

    def test_pending_upgrade_choices_survive_run_save_restore(self) -> None:
        snapshot = self.active_run_snapshot()
        snapshot.update({
            "rng": random.Random(12),
            "character_level": 2,
            "skill_points": 1,
            "pending_levelups": 1,
            "pending_upgrade_offers": [
                "might", "vitality", "scavenger",
            ],
        })
        state = RunState.from_snapshot(snapshot)
        serialized = state.to_snapshot()

        restored = save_manager.restore_run_payload(
            json.loads(json.dumps(serialized))
        )
        self.assertEqual(restored["pending_levelups"], 1)
        self.assertEqual(
            restored["pending_upgrade_offers"],
            ["might", "vitality", "scavenger"],
        )

    def test_traveler_shop_prices_and_purchases_are_real(self) -> None:
        offers = roll_shop_offers(random.Random(73), 100, 2)

        self.assertEqual(len(offers), 3)
        self.assertEqual(
            [offer.key for offer in offers],
            ["potion", "bomb", "equipment"],
        )
        for offer in offers:
            self.assertGreaterEqual(offer.price_percent, 30)
            self.assertLessEqual(offer.price_percent, 70)
            self.assertEqual(
                offer.price,
                (100 * offer.price_percent + 99) // 100,
            )
        self.assertGreater(sum(offer.price for offer in offers), 100)
        self.assertLessEqual(
            sum(sorted(offer.price for offer in offers)[:2]), 100
        )
        for balance in range(2, 21):
            small_offers = roll_shop_offers(
                random.Random(balance), balance, 1
            )
            for offer in small_offers:
                self.assertGreaterEqual(offer.price_percent, 30)
                self.assertLessEqual(offer.price_percent, 70)
                self.assertEqual(
                    offer.price_percent,
                    (offer.price * 100 + balance // 2) // balance,
                )

        potion = buy_shop_offer(offers[0], 100, 0, 0, ())
        self.assertEqual((potion.credits, potion.potions), (
            100 - offers[0].price, 1
        ))
        bomb = buy_shop_offer(offers[1], 100, 0, 0, ())
        self.assertEqual((bomb.credits, bomb.bombs), (
            100 - offers[1].price, 1
        ))
        equipment = buy_shop_offer(offers[2], 100, 0, 0, ())
        self.assertEqual(
            equipment.credits, 100 - offers[2].price
        )
        self.assertEqual(equipment.backpack_items, (offers[2].equipment,))
        self.assertEqual(
            shop_offer_status(offers[0], 100, 5, 0, ()),
            "POTIONS AU MAX",
        )
        assert offers[2].equipment is not None
        full_bag = (offers[2].equipment,) * Inventory().backpack_capacity
        self.assertEqual(
            shop_offer_status(offers[2], 100, 0, 0, full_bag),
            "SAC PLEIN",
        )

    def test_specialized_shops_refresh_cost_and_stock(self) -> None:
        alchemist = roll_shop_offers(
            random.Random(3), 100, 2, "alchemist"
        )
        self.assertEqual(
            [offer.key for offer in alchemist],
            ["potion", "potion", "bomb"],
        )
        smith = roll_shop_offers(
            random.Random(5), 100, 2, "blacksmith"
        )
        self.assertIsNotNone(smith[0].equipment)
        self.assertIsNotNone(smith[1].equipment)
        assert smith[0].equipment is not None
        assert smith[1].equipment is not None
        self.assertEqual(smith[0].equipment.slot, "weapon")
        self.assertEqual(smith[1].equipment.slot, "armor")
        artifact = roll_shop_offers(
            random.Random(7), 100, 3, "artifact"
        )
        self.assertEqual(
            [offer.key for offer in artifact],
            ["equipment", "equipment", "bomb"],
        )
        mysterious = roll_shop_offers(
            random.Random(9), 100, 2, "mysterious"
        )
        self.assertEqual(len(mysterious), 3)
        self.assertTrue(all(
            offer.key in {"potion", "bomb", "equipment"}
            for offer in mysterious
        ))
        self.assertEqual(shop_refresh_cost(1, 0), 5)
        self.assertEqual(shop_refresh_cost(1, 1), 10)
        self.assertEqual(shop_refresh_cost(3, 0), 7)
        self.assertIn(
            roll_merchant_type(random.Random(8), 3),
            {
                "traveler", "alchemist", "blacksmith",
                "mysterious", "artifact",
            },
        )
        with self.assertRaises(ValueError):
            roll_shop_offers(random.Random(1), 100, 1, "unknown")

    def test_graphical_shop_refresh_consumes_credits_and_replaces_stock(
            self) -> None:
        with (
            patch.object(
                popup_screens, "graphical_shop_popup",
                side_effect=[(-1, False), (None, False)]
            ),
            patch.object(
                popup_screens, "roll_shop_offers",
                wraps=roll_shop_offers
            ) as roll_offers,
        ):
            result = a_maze_ing.graphical_shop(
                None, random.Random(3),
                1, 100, 0, 0, [], "alchemist"
            )

        self.assertEqual(result[:3], (95, 0, 0))
        self.assertEqual(result[4], [])
        self.assertFalse(result[5])
        self.assertEqual(roll_offers.call_count, 2)

    def test_graphical_shop_can_be_browsed_without_credits(self) -> None:
        with (
            patch.object(
                popup_screens, "graphical_shop_popup",
                return_value=(None, False)
            ),
            patch.object(
                popup_screens, "roll_shop_offers",
                wraps=roll_shop_offers
            ) as roll_offers,
        ):
            result = a_maze_ing.graphical_shop(
                None, random.Random(12), 1, 0, 0, 0, [], "traveler"
            )

        self.assertEqual(result[:3], (0, 0, 0))
        self.assertEqual(roll_offers.call_args.args[1], 2)

    def test_chest_profiles_and_vendor_prices_are_bounded(self) -> None:
        self.assertEqual(
            [profile["key"] for profile in CHEST_DATA],
            ["supply", "ancient", "gilded"],
        )
        supply_rng = Mock()
        supply_rng.random.return_value = 0.1
        supply_rng.randint.side_effect = lambda low, high: low
        supply = roll_chest_reward(supply_rng, 1)
        self.assertEqual(supply.key, "supply")
        self.assertEqual(supply.title, "CACHE DE RAVITAILLEMENT")
        self.assertEqual((supply.credits, supply.potions), (2, 2))
        self.assertEqual(supply.experience, 15)

        ancient_rng = Mock()
        ancient_rng.random.return_value = 0.5
        ancient_rng.randint.side_effect = lambda low, high: high
        ancient = roll_chest_reward(ancient_rng, 1)
        self.assertEqual(ancient.key, "ancient")
        self.assertEqual(ancient.credits, 7)
        self.assertEqual(ancient.gear_chance, 0.45)

        gilded_rng = Mock()
        gilded_rng.random.return_value = 0.95
        gilded_rng.randint.side_effect = lambda low, high: high
        gilded = roll_chest_reward(gilded_rng, 4)
        self.assertEqual(gilded.key, "gilded")
        self.assertEqual(gilded.credits, 11)
        self.assertEqual(gilded.experience, 30)

        self.assertEqual(buy_potion(4, 2), (2, 3))
        with self.assertRaises(ValueError):
            buy_potion(1, 0)
        with self.assertRaises(ValueError):
            buy_potion(4, 5)
        with self.assertRaises(ValueError):
            roll_chest_reward(random.Random(1), 0)

    def test_battle_energy_recovers_each_turn_and_caps(self) -> None:
        self.assertEqual(recover_battle_energy(4, 10), 6)
        self.assertEqual(recover_battle_energy(9, 10), 10)
        self.assertEqual(recover_battle_energy(2, 10, 4), 6)

    def test_reveal_nearby_is_circular_and_clamped(self) -> None:
        discovered: set[tuple[int, int]] = set()
        reveal_nearby((0, 0), 5, 5, discovered, radius=2)

        self.assertIn((0, 0), discovered)
        self.assertIn((2, 0), discovered)
        self.assertNotIn((2, 2), discovered)
        self.assertTrue(all(0 <= x < 5 and 0 <= y < 5
                            for x, y in discovered))

    def test_active_run_checkpoint_restores_rng_and_discovery(self) -> None:
        grid, entry, exit_ = MazeGenerator.generate(8, 8, seed=4)
        rng_state = random.Random(12).getstate()
        snapshot = {
            "mode": "endless",
            "seed": 12,
            "grid": grid,
            "entry": entry,
            "exit": exit_,
            "position": (1, 0),
            "discovered": [(0, 0), (1, 0)],
            "monsters": [(2, 0)],
            "treasures": [(3, 0)],
            "level": 1,
            "health": 4,
            "max_health": 5,
            "potions": 1,
            "bombs": 2,
            "credits": 3,
            "score": 17,
            "high_contrast": False,
            "event_log": ["Run commencee."],
            "elapsed_seconds": 18,
            "rng_state": rng_state,
        }
        with tempfile.TemporaryDirectory() as directory:
            save_path = Path(directory) / "run.json"
            with patch.object(app_services, "RUN_SAVE_PATH", save_path):
                a_maze_ing.save_active_run(snapshot)
                restored = a_maze_ing.restore_active_run()

        self.assertIsNotNone(restored)
        assert restored is not None
        self.assertEqual(restored["grid"], grid)
        self.assertEqual(restored["position"], (1, 0))
        self.assertEqual(restored["discovered"], {(0, 0), (1, 0)})
        self.assertEqual(restored["rng"].getstate(), rng_state)
        self.assertEqual(restored["armor"], 0)
        self.assertEqual(restored["weapon_damage"], 0)
        self.assertEqual(restored["character_class"], DEFAULT_CLASS_ID)
        self.assertEqual(restored["cleared_features"], [])

    def test_all_game_modes_are_valid_in_active_run_saves(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for mode in MODES:
                path = Path(directory) / f"{mode}.json"
                snapshot = self.active_run_snapshot()
                snapshot["mode"] = mode
                with patch.object(app_services, "RUN_SAVE_PATH", path):
                    a_maze_ing.save_active_run(snapshot)
                    restored = a_maze_ing.restore_active_run()
                self.assertIsNotNone(restored)
                assert restored is not None
                self.assertEqual(restored["mode"], mode)

        snapshot.update({
            "armor": 2,
            "armor_name": "ARMURE DES VEILLEURS",
            "weapon_damage": 2,
            "weapon_name": "DAGUE DE FER",
            "character_class": "duelliste",
            "character_level": 3,
            "experience": 50,
            "skill_points": 1,
            "skill_ranks": {"lame-aigue": 1},
            "cleared_features": ["event:2:4:5", "secret:2:6:1"],
        })
        with tempfile.TemporaryDirectory() as directory:
            save_path = Path(directory) / "run.json"
            with patch.object(app_services, "RUN_SAVE_PATH", save_path):
                a_maze_ing.save_active_run(snapshot)
                restored = a_maze_ing.restore_active_run()

        self.assertIsNotNone(restored)
        assert restored is not None
        self.assertEqual(restored["armor"], 2)
        self.assertEqual(restored["armor_name"], "ARMURE DES VEILLEURS")
        self.assertEqual(restored["weapon_damage"], 2)
        self.assertEqual(restored["weapon_name"], "DAGUE DE FER")
        self.assertEqual(restored["character_class"], "duelliste")
        self.assertEqual(restored["character_level"], 3)
        self.assertEqual(restored["experience"], 50)
        self.assertEqual(restored["skill_points"], 1)
        self.assertEqual(restored["skill_ranks"], {"lame-aigue": 1})
        self.assertEqual(
            restored["cleared_features"],
            ["event:2:4:5", "secret:2:6:1"]
        )

    def test_legacy_active_run_is_migrated_after_validation(self) -> None:
        legacy = self.active_run_snapshot()
        with tempfile.TemporaryDirectory() as directory:
            save_path = Path(directory) / "run.json"
            save_path.write_text(json.dumps(legacy), encoding="utf-8")
            with patch.object(app_services, "RUN_SAVE_PATH", save_path):
                restored = a_maze_ing.restore_active_run()

            self.assertIsNotNone(restored)
            assert restored is not None
            self.assertEqual(restored["position"], (1, 0))
            self.assertEqual(restored["armor"], 0)
            envelope = json.loads(save_path.read_text(encoding="utf-8"))
            self.assertEqual(envelope["schema_version"], 1)
            self.assertEqual(envelope["format"], "a-maze-ing-run")
            self.assertTrue(save_path.with_name("run.json.bak").is_file())

    def test_legacy_run_migration_stays_in_the_selected_slot(self) -> None:
        legacy = self.active_run_snapshot()
        with tempfile.TemporaryDirectory() as directory:
            base_path = Path(directory) / "run.json"
            selected_path = save_path_for_slot(base_path, 2)
            legacy_contents = json.dumps(legacy)
            selected_path.write_text(legacy_contents, encoding="utf-8")
            with (
                patch.object(app_services, "RUN_SAVE_PATH", base_path),
            ):
                restored = a_maze_ing.restore_active_run(2)

            self.assertIsNotNone(restored)
            self.assertFalse(base_path.exists())
            migrated = json.loads(selected_path.read_text(encoding="utf-8"))
            self.assertEqual(migrated["format"], "a-maze-ing-run")
            self.assertEqual(
                backup_path(selected_path).read_text(encoding="utf-8"),
                legacy_contents,
            )

    def test_active_run_recovers_from_integrity_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            save_path = Path(directory) / "run.json"
            with patch.object(app_services, "RUN_SAVE_PATH", save_path):
                a_maze_ing.save_active_run(self.active_run_snapshot(17))
                a_maze_ing.save_active_run(self.active_run_snapshot(29))
                envelope = json.loads(save_path.read_text(encoding="utf-8"))
                envelope["payload"]["score"] = 999
                save_path.write_text(
                    json.dumps(envelope), encoding="utf-8"
                )

                restored = a_maze_ing.restore_active_run()

            self.assertIsNotNone(restored)
            assert restored is not None
            self.assertEqual(restored["score"], 17)
            self.assertEqual(
                restored["rng"].getstate(),
                random.Random(12).getstate()
            )
            repaired = json.loads(save_path.read_text(encoding="utf-8"))
            self.assertEqual(repaired["payload"]["score"], 17)
            self.assertTrue(
                save_path.with_name("run.json.corrupt").is_file()
            )

    def test_unrecoverable_active_run_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            save_path = Path(directory) / "run.json"
            damaged_contents = "{ invalid json"
            save_path.write_text(damaged_contents, encoding="utf-8")
            with patch.object(app_services, "RUN_SAVE_PATH", save_path):
                self.assertIsNone(a_maze_ing.restore_active_run())

            self.assertEqual(
                save_path.read_text(encoding="utf-8"), damaged_contents
            )

    def test_unsupported_save_version_is_rejected_without_deletion(
            self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            save_path = Path(directory) / "run.json"
            save_path.write_text(json.dumps({
                "format": "a-maze-ing-run",
                "schema_version": 99,
                "payload": {},
                "checksum": "unused",
            }), encoding="utf-8")
            with patch.object(app_services, "RUN_SAVE_PATH", save_path):
                self.assertIsNone(a_maze_ing.restore_active_run())

            self.assertTrue(save_path.is_file())

    def test_save_slots_keep_the_legacy_path_and_are_independent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base_path = Path(directory) / "run.json"
            self.assertEqual(save_path_for_slot(base_path, 1), base_path)
            self.assertEqual(
                save_path_for_slot(base_path, 2),
                Path(directory) / "run.slot2.json"
            )
            self.assertEqual(SAVE_SLOT_COUNT, 3)
            with (
                patch.object(app_services, "RUN_SAVE_PATH", base_path),
            ):
                a_maze_ing.save_active_run(self.active_run_snapshot(17), 1)
                a_maze_ing.save_active_run(self.active_run_snapshot(29), 2)

                first = a_maze_ing.restore_active_run(1)
                second = a_maze_ing.restore_active_run(2)
                a_maze_ing.clear_active_run(2)
                cleared = a_maze_ing.restore_active_run(2)
                still_present = a_maze_ing.restore_active_run(1)

            self.assertIsNotNone(first)
            self.assertIsNotNone(second)
            self.assertIsNone(cleared)
            self.assertIsNotNone(still_present)
            assert first is not None
            assert second is not None
            assert still_present is not None
            self.assertEqual(first["score"], 17)
            self.assertEqual(second["score"], 29)
            self.assertEqual(still_present["score"], 17)

    def test_typed_run_state_preserves_save_snapshot_shape(self) -> None:
        snapshot = self.active_run_snapshot(23)
        snapshot["rng"] = random.Random(91)
        state = RunState.from_snapshot(snapshot)
        serialized = state.to_snapshot()

        self.assertEqual(serialized["mode"], "endless")
        self.assertEqual(serialized["score"], 23)
        self.assertEqual(serialized["position"], (1, 0))
        self.assertEqual(serialized["discovered"], [(0, 0), (1, 0)])
        self.assertEqual(serialized["monsters"], [(2, 0)])
        restored = RunState.from_snapshot({
            **serialized,
            "rng": random.Random(),
        })
        restored_rng = random.Random()
        restored_rng.setstate(serialized["rng_state"])
        self.assertEqual(restored_rng.getstate(), serialized["rng_state"])
        self.assertEqual(restored.score, 23)

    def test_saves_package_owns_paths_migrations_and_atomic_writes(
            self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base_path = Path(directory) / "run.json"
            self.assertEqual(saves_slot_path(base_path, 1), base_path)

            migrated = migrate_legacy_run_payload({"seed": 12})
            self.assertEqual(migrated["character_class"], DEFAULT_CLASS_ID)
            self.assertEqual(migrated["character_level"], 1)
            self.assertEqual(
                restore_random_state([3, [1, 2], None]),
                (3, (1, 2), None),
            )

            target = Path(directory) / "record.json"
            atomic_write(target, '{"ok":true}')
            self.assertEqual(target.read_text(encoding="utf-8"),
                             '{"ok":true}')
            envelope = encode_envelope("test-format", {"ok": True}, 1)
            document = json.loads(envelope)
            self.assertEqual(
                verified_payload(document, "test-format", 1),
                {"ok": True},
            )
            saves_write_record(
                target, "test-format", {"ok": True},
                schema_version=1,
            )
            stored = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(
                verified_payload(stored, "test-format", 1),
                {"ok": True},
            )

    def test_new_run_slot_requires_overwrite_confirmation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base_path = Path(directory) / "run.json"
            profile = {"best_score": 0, "best_floor": 0}
            settings = {"high_contrast": False}
            with (
                patch.object(app_services, "RUN_SAVE_PATH", base_path),
                patch.object(menu_screens, "RUN_SAVE_PATH", base_path),
            ):
                a_maze_ing.save_active_run(self.active_run_snapshot(), 2)
                with patch.object(
                        menu_screens, "draw_action_menu",
                        side_effect=["endless", "slot:2", "replace"]
                ) as menu:
                    selected = a_maze_ing.graphical_main_menu(
                        Mock(), Mock(), profile, settings
                    )

            self.assertEqual(selected, "endless:2")
            self.assertEqual(menu.call_count, 3)

    def test_graphical_save_slot_labels_fit_the_menu_buttons(self) -> None:
        with (
            patch.object(menu_screens, "has_save", return_value=True),
            patch.object(
                menu_screens, "draw_action_menu",
                side_effect=["slot:1", "cancel"]
            ) as menu,
        ):
            self.assertIsNone(
                choose_graphical_save_slot(Mock(), Mock(), "new")
            )

        options = menu.call_args_list[0].args[4]
        labels = [label for label, _ in options]
        self.assertEqual(
            labels,
            [
                "SLOT 1 - OCCUPE",
                "SLOT 2 - OCCUPE",
                "SLOT 3 - OCCUPE",
                "RETOUR",
            ],
        )
        self.assertTrue(all(len(label) <= 15 for label in labels))

    def test_graphical_stats_sheet_fits_minimum_window_and_closes_with_tab(
            self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = Mock()
            clock.get_time.return_value = 0
            close_event = game_pygame.event.Event(
                game_pygame.KEYDOWN, {"key": game_pygame.K_TAB}
            )
            with (
                patch.object(a_maze_ing.GAME_UI, "draw_menu_background"),
                patch.object(a_maze_ing.GAME_UI, "draw_panel"),
                patch.object(menu_screens, "draw_text") as draw_text,
                patch.object(game_pygame.display, "flip"),
                patch.object(
                    game_pygame.event, "get", return_value=[close_event]
                ),
            ):
                self.assertTrue(a_maze_ing.show_graphical_run_status(
                    screen, clock, [
                        "STATISTIQUES",
                        "PV: 10/10 | Armure: 2 | Arme: 3",
                        "PROGRESSION",
                        "Niveau: 1/20 | XP: 0/100",
                    ]
                ))

            rendered_text = [
                call.args[1] for call in draw_text.call_args_list
            ]
            self.assertIn("CHRONIQUE DU HEROS", rendered_text)
            self.assertIn("TAB / ECHAP / ENTREE : FERMER", rendered_text)
        finally:
            game_pygame.quit()

    def test_continue_menu_selects_the_requested_slot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base_path = Path(directory) / "run.json"
            profile = {"best_score": 0, "best_floor": 0}
            settings = {"high_contrast": False}
            with (
                patch.object(app_services, "RUN_SAVE_PATH", base_path),
                patch.object(menu_screens, "RUN_SAVE_PATH", base_path),
            ):
                a_maze_ing.save_active_run(self.active_run_snapshot(), 2)
                with patch.object(
                        menu_screens, "draw_action_menu",
                        side_effect=["continue", "slot:2"]
                ):
                    selected = a_maze_ing.graphical_main_menu(
                        Mock(), Mock(), profile, settings
                    )

            self.assertEqual(selected, "continue:2")

    def test_autosave_setting_persists_and_controls_checkpoint_saves(
            self) -> None:
        settings = {
            "high_contrast": True,
            "autosave_mode": "floor",
            "audio_enabled": False,
            "music_volume": 0.2,
            "effects_volume": 0.9,
            "music_track": "",
        }
        with tempfile.TemporaryDirectory() as directory:
            settings_path = Path(directory) / "settings.json"
            with patch.object(app_services, "SETTINGS_PATH", settings_path):
                save_app_settings(settings)
                restored = load_app_settings()

            self.assertEqual(restored, settings)

        self.assertTrue(should_autosave_checkpoint(
            {"autosave_mode": "actions"}, True
        ))
        self.assertFalse(should_autosave_checkpoint(
            {"autosave_mode": "actions"}, False
        ))
        self.assertFalse(should_autosave_checkpoint(
            {"autosave_mode": "floor"}, True
        ))

    def test_audio_settings_validate_and_migrate_defaults(self) -> None:
        self.assertEqual(
            normalize_audio_settings({}), DEFAULT_AUDIO_SETTINGS
        )
        self.assertEqual(
            normalize_audio_settings({"music_volume": 0.25}),
            {
                "audio_enabled": True,
                "music_volume": 0.25,
                "effects_volume": 0.7,
                "music_track": "",
            },
        )
        for invalid in (
                {"music_volume": -0.1},
                {"effects_volume": 1.1},
                {"audio_enabled": 1},
                {"music_track": "..\\outside.mp3"}):
            with self.assertRaises(ValueError):
                normalize_audio_settings(invalid)

    def test_application_settings_normalize_and_fill_defaults(self) -> None:
        self.assertEqual(normalize_app_settings({}), DEFAULT_APP_SETTINGS)
        normalized = normalize_app_settings({
            "high_contrast": True,
            "autosave_mode": "floor",
            "audio_enabled": False,
            "music_volume": 0.25,
            "effects_volume": 0.8,
        })
        self.assertTrue(normalized["high_contrast"])
        self.assertEqual(normalized["autosave_mode"], "floor")
        self.assertFalse(normalized["audio_enabled"])
        self.assertEqual(normalized["music_volume"], 0.25)
        fallback = normalize_app_settings({
            "high_contrast": "invalid",
            "autosave_mode": "invalid",
            "music_volume": 2.0,
        })
        self.assertFalse(fallback["high_contrast"])
        self.assertEqual(fallback["autosave_mode"], "actions")
        self.assertEqual(fallback["music_volume"], 0.35)

    def test_audio_manager_reports_unavailable_mixer_and_degrades_safely(
            self) -> None:
        backend = SimpleNamespace(
            error=RuntimeError,
            mixer=SimpleNamespace(
                quit=Mock(),
                init=Mock(side_effect=RuntimeError("no audio device"))
            ),
        )
        manager = AudioManager(backend)
        output = StringIO()
        with redirect_stderr(output):
            initialized = manager.initialize(DEFAULT_AUDIO_SETTINGS)

        self.assertFalse(initialized)
        self.assertFalse(manager.play_event("combat"))
        self.assertIn("no audio device", output.getvalue())
        with self.assertRaises(ValueError):
            manager.play_event("unknown")

    def test_audio_manager_builds_procedural_loop_and_effects(self) -> None:
        music_channel = Mock()
        music_channel.get_busy.return_value = False
        effects_channel = Mock()
        mixer = SimpleNamespace(
            quit=Mock(),
            init=Mock(),
            set_num_channels=Mock(),
            Channel=Mock(side_effect=[music_channel, effects_channel]),
            Sound=Mock(return_value=Mock()),
            music=Mock(),
        )
        manager = AudioManager(
            SimpleNamespace(error=RuntimeError, mixer=mixer)
        )

        self.assertTrue(manager.initialize(DEFAULT_AUDIO_SETTINGS))
        self.assertEqual(mixer.Sound.call_count, 10)
        self.assertGreater(
            len(mixer.Sound.call_args_list[0].kwargs["buffer"]), 1000
        )
        self.assertTrue(manager.play_event("chest_open"))
        self.assertTrue(manager.play_event("critical_hit"))
        manager.configure({
            "audio_enabled": False,
            "music_volume": 0.35,
            "effects_volume": 0.7,
            "music_track": "",
        })
        music_channel.stop.assert_called_once()
        effects_channel.stop.assert_called_once()

    def test_audio_manager_loads_selected_mp3_from_audio_directory(
            self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            track_path = Path(directory) / "dungeon.mp3"
            track_path.write_bytes(b"mp3 test placeholder")
            (Path(directory) / "ignore.ogg").write_bytes(b"ogg")
            (Path(directory) / "folder").mkdir()
            music_channel = Mock()
            effects_channel = Mock()
            music = Mock()
            mixer = SimpleNamespace(
                quit=Mock(),
                init=Mock(),
                set_num_channels=Mock(),
                Channel=Mock(side_effect=[music_channel, effects_channel]),
                Sound=Mock(return_value=Mock()),
                music=music,
            )
            manager = AudioManager(
                SimpleNamespace(error=RuntimeError, mixer=mixer),
                audio_directory=Path(directory),
            )

            self.assertEqual(manager.music_tracks(), ["dungeon.mp3"])
            initialized = manager.initialize({
                **DEFAULT_AUDIO_SETTINGS,
                "music_track": "dungeon.mp3",
            })
            self.assertTrue(initialized)

        music.load.assert_called_once_with(str(track_path))
        music.play.assert_called_once_with(-1, fade_ms=800)
        music_channel.play.assert_not_called()

    def test_settings_menu_selects_and_persists_mp3(self) -> None:
        settings: dict[str, Any] = {
            "high_contrast": False,
            "autosave_mode": "actions",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with (
                patch.object(app_services, "SETTINGS_PATH", path),
                patch.object(a_maze_ing.AUDIO, "music_tracks",
                             return_value=["dungeon.mp3"]),
                patch.object(a_maze_ing.AUDIO, "configure") as configure,
                patch.object(
                    menu_screens, "draw_action_menu",
                    side_effect=[
                        "music_track", "track:dungeon.mp3", "back",
                    ],
                ),
            ):
                show_graphical_settings(Mock(), Mock(), settings)
                restored = load_app_settings()

        self.assertEqual(settings["music_track"], "dungeon.mp3")
        self.assertEqual(restored["music_track"], "dungeon.mp3")
        configure.assert_called_once()

    def test_battle_input_skips_queued_pointer_motion(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            motion = game_pygame.event.Event(
                game_pygame.MOUSEMOTION,
                pos=(120, 200), rel=(4, 2), buttons=(0, 0, 0),
            )
            click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                button=1, pos=(200, 320),
            )
            with (
                patch.object(game_pygame.event, "get",
                             return_value=[motion, click]),
                patch.object(game_pygame.event, "wait") as wait,
            ):
                self.assertIs(wait_for_battle_input(), click)
                wait.assert_not_called()
        finally:
            game_pygame.quit()

    def test_settings_menu_cycles_and_persists_music_volume(self) -> None:
        settings: dict[str, Any] = {
            "high_contrast": False,
            "autosave_mode": "actions",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with patch.object(app_services, "SETTINGS_PATH", path):
                with patch.object(
                        menu_screens, "draw_action_menu",
                        side_effect=["music", "back"]):
                    with patch.object(a_maze_ing.AUDIO, "configure"):
                        show_graphical_settings(Mock(), Mock(), settings)
                restored = load_app_settings()

        self.assertEqual(settings["music_volume"], 0.6)
        self.assertEqual(restored["music_volume"], 0.6)

    def test_legacy_profile_is_migrated_to_versioned_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            legacy_contents = json.dumps({
                "best_score": 125,
                "best_floor": 7,
            })
            path.write_text(legacy_contents, encoding="utf-8")
            with patch.object(app_services, "PROFILE_PATH", path):
                profile = load_profile()

            envelope = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(profile, {"best_score": 125, "best_floor": 7})
            self.assertEqual(envelope["format"], "a-maze-ing-profile")
            self.assertEqual(envelope["schema_version"], 1)
            self.assertEqual(envelope["payload"], profile)
            self.assertEqual(
                backup_path(path).read_text(encoding="utf-8"),
                legacy_contents,
            )

    def test_meta_progress_migrates_and_persists_in_separate_record(
            self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meta.json"
            legacy = {
                "shards": 8,
                "unlocked_upgrades": ["veteran_vitality"],
                "unlocked_classes": ["occultiste"],
                "unlocked_modes": [],
                "achievements": ["first_boss"],
                "boss_claims": ["seed-1:1"],
            }
            legacy_contents = json.dumps(legacy)
            path.write_text(legacy_contents, encoding="utf-8")

            restored = load_meta_progress_record(path)
            envelope = json.loads(path.read_text(encoding="utf-8"))
            expected = dict(legacy, bestiary=[])
            self.assertEqual(restored, expected)
            self.assertEqual(envelope["format"], "a-maze-ing-meta")
            self.assertEqual(envelope["payload"], expected)
            self.assertEqual(
                backup_path(path).read_text(encoding="utf-8"),
                legacy_contents,
            )

            updated = purchase_upgrade(restored, "field_rations")
            updated, discovered = record_monster_discovery(
                updated, "crypt_rat"
            )
            self.assertTrue(discovered)
            write_meta_progress_record(path, updated)
            reloaded = load_meta_progress_record(path)
            self.assertEqual(reloaded, updated)
            reloaded, discovered = record_monster_discovery(
                reloaded, "crypt_rat"
            )
            self.assertFalse(discovered)
            self.assertEqual(reloaded["bestiary"], ["crypt_rat"])

    def test_invalid_meta_progress_is_rejected_without_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meta.json"
            malformed = json.dumps({"shards": -1})
            path.write_text(malformed, encoding="utf-8")

            with self.assertRaises(ValueError):
                load_meta_progress_record(path)
            self.assertEqual(
                path.read_text(encoding="utf-8"), malformed
            )

    def test_legacy_run_history_is_migrated_without_losing_recent_entries(
            self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            legacy_entries = [f"event-{index}" for index in range(10)]
            legacy_contents = json.dumps(legacy_entries, ensure_ascii=False)
            path.write_text(legacy_contents, encoding="utf-8")
            with patch.object(app_services, "RUN_HISTORY_PATH", path):
                entries = load_run_history()

            envelope = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(entries, legacy_entries[-8:])
            self.assertEqual(envelope["format"], "a-maze-ing-history")
            self.assertEqual(envelope["schema_version"], 1)
            self.assertEqual(envelope["payload"], {"entries": entries})
            self.assertEqual(
                backup_path(path).read_text(encoding="utf-8"),
                legacy_contents,
            )

    def test_corrupt_profile_recovers_backup_and_preserves_bad_primary(
            self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            damaged = '{"schema_version":'
            with patch.object(app_services, "PROFILE_PATH", path):
                save_profile({"best_score": 40, "best_floor": 2})
                save_profile({"best_score": 80, "best_floor": 4})
                previous_backup = backup_path(path).read_bytes()
                path.write_text(damaged, encoding="utf-8")
                profile = load_profile()

            envelope = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(profile, {"best_score": 40, "best_floor": 2})
            self.assertEqual(envelope["payload"], profile)
            self.assertTrue(path.with_name(path.name + ".corrupt").is_file())
            self.assertEqual(backup_path(path).read_bytes(),
                             previous_backup)

    def test_failed_record_write_keeps_previous_profile_intact(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            with patch.object(app_services, "PROFILE_PATH", path):
                save_profile({"best_score": 40, "best_floor": 2})
                previous = path.read_bytes()
                with patch.object(
                        save_manager, "_atomic_write",
                        side_effect=OSError("disk full")):
                    save_profile({"best_score": 80, "best_floor": 4})

            self.assertEqual(path.read_bytes(), previous)

    def test_malformed_profile_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            malformed = json.dumps({"best_score": -1, "best_floor": 4})
            path.write_text(malformed, encoding="utf-8")
            with patch.object(app_services, "PROFILE_PATH", path):
                profile = load_profile()

            self.assertEqual(profile, {"best_score": 0, "best_floor": 0})
            self.assertEqual(path.read_text(encoding="utf-8"), malformed)

    def test_clear_save_removes_only_primary_and_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            other_path = Path(directory) / "run.slot2.json"
            path.write_text("primary", encoding="utf-8")
            backup_path(path).write_text("backup", encoding="utf-8")
            other_path.write_text("other slot", encoding="utf-8")

            clear_save(path)

            self.assertFalse(path.exists())
            self.assertFalse(backup_path(path).exists())
            self.assertEqual(other_path.read_text(encoding="utf-8"),
                             "other slot")

    def test_settings_menu_toggles_and_persists_autosave_mode(self) -> None:
        settings: dict[str, Any] = {
            "high_contrast": False,
            "autosave_mode": "actions",
        }
        with tempfile.TemporaryDirectory() as directory:
            settings_path = Path(directory) / "settings.json"
            with (
                patch.object(app_services, "SETTINGS_PATH", settings_path),
                patch.object(
                    menu_screens, "draw_action_menu",
                    side_effect=["autosave", "back"]
                ),
            ):
                show_graphical_settings(Mock(), Mock(), settings)
                restored = load_app_settings()

        self.assertEqual(settings["autosave_mode"], "floor")
        self.assertEqual(restored["autosave_mode"], "floor")

    def test_gothic_maze_renderer_smoke(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            grid, entry, exit_ = MazeGenerator.generate(
                8, 8, seed=3, perfect=True
            )
            screen = game_pygame.Surface((800, 720))
            discovered = {
                (x, y) for y in range(len(grid))
                for x in range(len(grid[0]))
            }
            draw_graphical_maze(
                screen, grid, entry, exit_, entry, set(), set(), 1,
                5, 5, 1, 1, 0, discovered=discovered,
                dungeon_overlay=generate_dungeon_overlay(
                    grid, entry, exit_, 42, 1
                ),
                character_level=2, experience=50
            )
            self.assertEqual(a_maze_ing.GAME_UI.character_level, 2)
            self.assertEqual(a_maze_ing.GAME_UI.experience, 50)
            self.assertEqual(
                screen.get_at((640, 146))[:3],
                a_maze_ing.PALETTE["blood"]
            )
            self.assertEqual(
                screen.get_at((640, 175))[:3],
                a_maze_ing.PALETTE["mystic"]
            )
            self.assertNotEqual(
                screen.get_at((640, 175)), screen.get_at((700, 175))
            )
            preview_layout = draw_generator_preview(
                a_maze_ing.GAME_UI, screen, grid, entry, exit_,
                MazeGenerator.shortest_path(grid, entry, exit_),
                42, "dfs", 1.0, (0, 0), True, True, set(), "Preview"
            )
            self.assertEqual(preview_layout.cell_at((
                preview_layout.board_x + 1,
                preview_layout.board_y + 1,
            )), (0, 0))
            commands = a_maze_ing.GAME_UI.draw_battle_scene(
                screen, "GARDIEN DES CRYPTES", 6, 8, 4, 5, 1, 1, 3,
                ["ATTAQUER", "POTION", "FUIR", "BOMBE", "REPOS +4 EN"],
                set(), 1,
                False, ["Tu frappes: -2 PV."],
                enemy_intent="CHARGE TELEGRAPHIEE",
                player_damage_popup="-2 PV",
                enemy_damage_popup="-3 PV",
            )
            boss_commands = a_maze_ing.GAME_UI.draw_battle_scene(
                screen, "ROITELET NULL", 12, 16, 3, 5, 0, 1, 1,
                ["ATTAQUE", "OBJETS", "TALENT", "TACTIQUE"],
                {2, 3}, None, True, ["Boss: -2 PV."]
            )
            chest_buttons = a_maze_ing.GAME_UI.draw_treasure_popup(
                screen, "COFFRE ANCIEN", ["Une serrure cede."],
                ["OUVRIR", "PLUS TARD"]
            )
            self.assertEqual(screen.get_size(), (800, 720))
            self.assertEqual(len(commands), 5)
            self.assertEqual(len(boss_commands), 4)
            self.assertEqual(len(chest_buttons), 2)
            self.assertTrue(all(
                button.top >= 720 - 220 - 28 + 39
                and button.bottom <= 720 - 28
                for button in commands
            ))
            self.assertTrue(commands[0].collidepoint(commands[0].center))
            self.assertTrue(all(
                button.height >= 50 for button in boss_commands
            ))
            self.assertTrue(all(
                button.top >= 720 // 2
                and button.width >= 300
                and button.height >= 120
                and button.bottom <= 720 - 28
                for button in boss_commands
            ))
            small_screen = game_pygame.Surface((640, 480))
            small_buttons = a_maze_ing.GAME_UI.draw_battle_scene(
                small_screen, "ROITELET NULL", 12, 16, 3, 5, 0, 1, 1,
                ["ATTAQUE", "OBJETS", "TALENT", "TACTIQUE"],
                {2, 3}, None, True, ["Boss: -2 PV."]
            )
            self.assertTrue(all(
                button.top >= 480 // 2
                and button.bottom <= 480 - 28
                and button.width >= 250
                and button.height >= 70
                for button in small_buttons
            ))
            self.assertTrue(
                chest_buttons[0].collidepoint(chest_buttons[0].center)
            )
        finally:
            game_pygame.quit()

    def test_combat_menu_ignores_number_keys_and_uses_clicks(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            number_key = game_pygame.event.Event(
                game_pygame.KEYDOWN, key=game_pygame.K_1, repeat=False
            )
            click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN, button=1, pos=(200, 320)
            )
            with (
                patch.object(game_pygame.event, "get",
                             side_effect=[[number_key], [click]]),
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.mouse, "get_pos",
                             return_value=(0, 0)),
                patch.object(a_maze_ing.GAME_UI, "draw_button",
                             wraps=a_maze_ing.GAME_UI.draw_button) as draw,
            ):
                selected = a_maze_ing.draw_action_menu(
                    screen, Mock(), "COMBAT", "Choisis une action.",
                    [("ATTAQUE", "attack"), ("OBJETS", "items"),
                     ("TALENT", "skill"), ("TACTIQUE", "tactics")],
                    activate_on_press=True,
                    click_only=True
                )

            self.assertEqual(selected, "attack")
            self.assertTrue(draw.call_args_list)
            self.assertTrue(all(
                call.args[4] == 0 for call in draw.call_args_list
            ))
        finally:
            game_pygame.quit()

    def test_maze_board_cache_tracks_exploration_changes(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            grid, entry, exit_ = MazeGenerator.generate(
                8, 8, seed=3, perfect=True
            )
            screen = game_pygame.Surface((256, 256))
            discovered = {entry}
            draw_args = (
                screen, grid, (0, 0), 16, 0, discovered,
                MazeGenerator.N, MazeGenerator.W,
                MazeGenerator.E, MazeGenerator.S
            )
            a_maze_ing.GAME_UI.draw_maze_board(*draw_args)
            initial_layer = a_maze_ing.GAME_UI._maze_surface
            initial_fog = a_maze_ing.GAME_UI._fog_surface
            unseen = next(
                (x, y) for y, row in enumerate(grid)
                for x in range(len(row)) if (x, y) not in discovered
            )
            unseen_pixel = (
                unseen[0] * 16 + 8,
                unseen[1] * 16 + 8
            )
            covered_pixel = screen.get_at(unseen_pixel)
            a_maze_ing.GAME_UI.draw_maze_board(*draw_args)
            self.assertIs(a_maze_ing.GAME_UI._maze_surface, initial_layer)
            self.assertIs(a_maze_ing.GAME_UI._fog_surface, initial_fog)

            discovered.add(unseen)
            a_maze_ing.GAME_UI.draw_maze_board(*draw_args)
            self.assertIs(a_maze_ing.GAME_UI._maze_surface, initial_layer)
            self.assertIsNot(a_maze_ing.GAME_UI._fog_surface, initial_fog)
            self.assertNotEqual(screen.get_at(unseen_pixel), covered_pixel)

            a_maze_ing.GAME_UI.draw_maze_board(
                *(draw_args + ("frostcrypt",))
            )
            self.assertIsNot(a_maze_ing.GAME_UI._maze_surface, initial_layer)

            map_rect = game_pygame.Rect(0, 0, 80, 40)
            map_args = (
                screen, map_rect, grid, discovered, entry, entry, exit_
            )
            a_maze_ing.GAME_UI.draw_minimap(*map_args)
            initial_minimap = a_maze_ing.GAME_UI._minimap_surface
            a_maze_ing.GAME_UI.draw_minimap(*map_args)
            self.assertIs(
                a_maze_ing.GAME_UI._minimap_surface, initial_minimap
            )

            discovered.add((2, 0))
            a_maze_ing.GAME_UI.draw_minimap(*map_args)
            self.assertIsNot(
                a_maze_ing.GAME_UI._minimap_surface, initial_minimap
            )
        finally:
            game_pygame.quit()

    def test_minimap_marks_visible_monsters_and_treasures(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        previous_biome = a_maze_ing.GAME_UI.biome_key
        try:
            grid, entry, exit_ = MazeGenerator.generate(
                4, 4, seed=7, perfect=True
            )
            screen = game_pygame.Surface((160, 160))
            discovered = {
                (x, y) for y in range(4) for x in range(4)
            }
            monsters = {(1, 1)}
            treasures = {(2, 1)}
            a_maze_ing.GAME_UI.biome_key = "catacombs"
            a_maze_ing.GAME_UI.draw_minimap(
                screen, game_pygame.Rect(0, 0, 160, 160), grid,
                discovered, (1, 2), entry, exit_, monsters, treasures
            )
            minimap_layer = a_maze_ing.GAME_UI._minimap_surface
            marker_rect = game_pygame.Rect(54, 54, 12, 12)
            map_tile = minimap_layer.subsurface(marker_rect).copy()
            rendered_monster = screen.subsurface(marker_rect).copy()
            self.assertNotEqual(
                game_pygame.image.tobytes(rendered_monster, "RGBA"),
                game_pygame.image.tobytes(map_tile, "RGBA")
            )

            a_maze_ing.GAME_UI.draw_minimap(
                screen, game_pygame.Rect(0, 0, 160, 160), grid,
                discovered, (1, 2), entry, exit_, monsters, treasures,
                shops={(0, 3)}
            )
            shop_rect = game_pygame.Rect(14, 134, 12, 12)
            self.assertNotEqual(
                game_pygame.image.tobytes(
                    screen.subsurface(shop_rect), "RGBA"
                ),
                game_pygame.image.tobytes(
                    minimap_layer.subsurface(shop_rect), "RGBA"
                )
            )

            monsters.clear()
            a_maze_ing.GAME_UI.draw_minimap(
                screen, game_pygame.Rect(0, 0, 160, 160), grid,
                discovered, (1, 2), entry, exit_, monsters, treasures
            )
            self.assertIs(a_maze_ing.GAME_UI._minimap_surface, minimap_layer)
            self.assertEqual(
                game_pygame.image.tobytes(
                    screen.subsurface(marker_rect), "RGBA"
                ),
                game_pygame.image.tobytes(map_tile, "RGBA")
            )
        finally:
            a_maze_ing.GAME_UI.biome_key = previous_biome
            game_pygame.quit()

    def test_maze_board_preserves_fog_layer_composition(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            grid, _, _ = MazeGenerator.generate(8, 8, seed=3, perfect=True)
            discovered = {
                (x, y) for y in range(len(grid)) for x in range(4)
            }
            cell_size = 16
            padding = 2
            thickness = max(6, cell_size // 3)
            reference = game_pygame.Surface(
                (padding * 2 + 8 * cell_size,) * 2
            )
            reference.fill((0, 0, 0))

            for y, row in enumerate(grid):
                for x, cell in enumerate(row):
                    px = padding + x * cell_size
                    py = padding + y * cell_size
                    if (x, y) not in discovered:
                        game_pygame.draw.rect(
                            reference, a_maze_ing.PALETTE["charcoal"],
                            (px, py, cell_size, cell_size)
                        )
                        continue

                    a_maze_ing.GAME_UI.draw_floor(
                        reference, (px, py), cell_size,
                        (x * 13 + y * 7) % 8, 0
                    )
                    walls = (
                        (
                            MazeGenerator.N,
                            game_pygame.Rect(
                                px, py - thickness // 2,
                                cell_size, thickness
                            )
                        ),
                        (
                            MazeGenerator.W,
                            game_pygame.Rect(
                                px - thickness // 2, py,
                                thickness, cell_size
                            )
                        )
                    )
                    for direction, wall_rect in walls:
                        if cell & direction:
                            a_maze_ing.GAME_UI.draw_wall(
                                reference, wall_rect, x * 7 + y * 11, 0
                            )
                    east_unknown = (
                        x + 1 < len(row) and (x + 1, y) not in discovered
                    )
                    south_unknown = (
                        y + 1 < len(grid) and (x, y + 1) not in discovered
                    )
                    if cell & MazeGenerator.E and (
                            x == len(row) - 1 or east_unknown):
                        a_maze_ing.GAME_UI.draw_wall(
                            reference,
                            game_pygame.Rect(
                                px + cell_size - thickness // 2, py,
                                thickness, cell_size
                            ),
                            x * 7 + y * 11 + 1, 0
                        )
                    if cell & MazeGenerator.S and (
                            y == len(grid) - 1 or south_unknown):
                        a_maze_ing.GAME_UI.draw_wall(
                            reference,
                            game_pygame.Rect(
                                px, py + cell_size - thickness // 2,
                                cell_size, thickness
                            ),
                            x * 7 + y * 11 + 2, 0
                        )

            actual = game_pygame.Surface(reference.get_size())
            actual.fill((0, 0, 0))
            a_maze_ing.GAME_UI.draw_maze_board(
                actual, grid, (padding, padding), cell_size, 0, discovered,
                MazeGenerator.N, MazeGenerator.W,
                MazeGenerator.E, MazeGenerator.S
            )
            self.assertEqual(
                game_pygame.image.tobytes(actual, "RGB"),
                game_pygame.image.tobytes(reference, "RGB")
            )
        finally:
            game_pygame.quit()

    def test_expanded_minimap_uses_large_map_surface(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            grid, entry, exit_ = MazeGenerator.generate(
                8, 8, seed=3, perfect=True
            )
            screen = game_pygame.Surface((1100, 760))
            discovered = {
                (x, y) for y in range(len(grid))
                for x in range(len(grid[0]))
            }
            a_maze_ing.GAME_UI.minimap_expanded = False
            draw_graphical_maze(
                screen, grid, entry, exit_, entry, set(), set(), 1,
                5, 5, 1, 1, 0, discovered=discovered
            )
            compact_size = a_maze_ing.GAME_UI._minimap_surface.get_size()

            a_maze_ing.GAME_UI.minimap_expanded = True
            draw_graphical_maze(
                screen, grid, entry, exit_, entry, set(), set(), 1,
                5, 5, 1, 1, 0, discovered=discovered
            )
            expanded_size = a_maze_ing.GAME_UI._minimap_surface.get_size()
            self.assertGreater(expanded_size[0], compact_size[0])
            self.assertGreater(expanded_size[1], compact_size[1])
        finally:
            a_maze_ing.GAME_UI.minimap_expanded = False
            a_maze_ing.GAME_UI.character_level = 1
            a_maze_ing.GAME_UI.experience = 0
            game_pygame.quit()
            a_maze_ing.GAME_UI._fonts.clear()

    def test_upgrade_cards_fit_two_resolutions(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            ui = a_maze_ing.GothicUI()
            offers = tuple(
                UPGRADES[key] for key in list(UPGRADES)[:3]
            )
            for size in ((800, 720), (640, 480)):
                screen = game_pygame.Surface(size)
                choices = ui.draw_upgrade_choice(
                    screen, 3, offers, {}, {}
                )
                self.assertEqual(len(choices), 3)
                for choice in choices:
                    self.assertGreaterEqual(choice.left, 0)
                    self.assertGreaterEqual(choice.top, 0)
                    self.assertLessEqual(choice.right, size[0])
                    self.assertLessEqual(choice.bottom, size[1])
                    self.assertTrue(choice.collidepoint(choice.center))
        finally:
            game_pygame.quit()
            ui._fonts.clear()

    def test_vignette_shades_scene_edges_without_dim_center(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((200, 120))
            screen.fill((216, 203, 176))
            ui = a_maze_ing.GothicUI()
            ui.draw_vignette(
                screen, screen.get_rect(),
                VISUAL_EFFECTS["vignette_alpha"]
            )
            self.assertLess(screen.get_at((1, 60)).r, 216)
            self.assertEqual(screen.get_at((100, 60))[:3], (216, 203, 176))
        finally:
            game_pygame.quit()

    def test_only_boss_battles_use_the_dark_fantasy_bat(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            ui = a_maze_ing.GothicUI()
            with patch.object(ui, "blit_sprite") as sprite_draw:
                ui.draw_battle_scene(
                    screen, "GARDIEN DES CRYPTES", 6, 8, 4, 5, 1, 1, 3,
                    ["ATTAQUE"], set(), None, False, []
                )
                self.assertEqual(
                    next(
                        call.args[1] for call in sprite_draw.call_args_list
                        if call.args[1] != DUST_MOTES
                    ),
                    monster_sprite("GARDIEN DES CRYPTES", ui.biome_key),
                )

                sprite_draw.reset_mock()
                ui.draw_battle_scene(
                    screen, "ROITELET NULL", 12, 16, 3, 5, 0, 1, 1,
                    ["ATTAQUE"], set(), None, True, []
                )
                self.assertEqual(
                    next(
                        call.args[1] for call in sprite_draw.call_args_list
                        if call.args[1] != DUST_MOTES
                    ),
                    BOSS_BAT
                )
        finally:
            game_pygame.quit()
            ui._fonts.clear()

    def test_boss_victory_interstitial_renders_congratulations(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = Mock()
            rendered_text: list[str] = []

            def capture_text(
                    _screen: Any, text: str, *_args: Any,
                    **_kwargs: Any) -> None:
                rendered_text.append(text)

            with (
                patch.object(a_maze_ing.GAME_UI, "draw_menu_background"),
                patch.object(a_maze_ing.GAME_UI, "draw_panel"),
                patch.object(
                    battle_screens, "draw_text", side_effect=capture_text
                ),
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "get", return_value=[]),
            ):
                shown = show_boss_victory(
                    screen, clock, "GARDIEN DES CRYPTES", 3, 0.02
                )

            self.assertTrue(shown)
            self.assertIn("BOSS VAINCU", rendered_text)
            self.assertIn(
                "FELICITATIONS, GARDIEN DES CRYPTES EST TOMBE.",
                rendered_text,
            )
        finally:
            game_pygame.quit()

    def test_class_selector_previews_sprites_without_overflow(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            ui = a_maze_ing.GothicUI()
            available_classes = PLAYABLE_CLASSES + (
                get_character_class("occultiste"),
            )
            with (
                patch.object(ui, "draw_menu_background"),
                patch.object(ui, "draw_panel"),
                patch.object(ui, "draw_button"),
                patch.object(ui, "text"),
                patch.object(ui, "blit_sprite") as sprite_draw,
            ):
                buttons = ui.draw_class_selector(
                    screen, available_classes, 0
                )

            self.assertEqual(len(buttons), len(available_classes) + 1)
            for rect in buttons:
                self.assertGreaterEqual(rect.left, 0)
                self.assertGreaterEqual(rect.top, 0)
                self.assertLessEqual(rect.right, screen.get_width())
                self.assertLessEqual(rect.bottom, screen.get_height())
            previewed = {
                call.args[1].path for call in sprite_draw.call_args_list
            }
            expected = {
                player_sprite(character_class.key).path
                for character_class in available_classes
            }
            self.assertEqual(previewed, expected)
        finally:
            game_pygame.quit()

    def test_maze_walls_render_with_visible_depth(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            grid, _, _ = MazeGenerator.generate(4, 4, seed=13)
            screen = game_pygame.Surface((240, 240))
            ui = a_maze_ing.GothicUI()

            def wall_surface(
                    width: int, height: int, *_: Any) -> Any:
                return game_pygame.Surface(
                    (max(1, width), max(1, height))
                )

            with (
                patch.object(ui, "draw_floor"),
                patch.object(ui, "draw_wall"),
                patch.object(
                    ui, "wall_tile", side_effect=wall_surface
                ) as wall_tiles,
            ):
                ui.draw_maze_board(
                    screen, grid, (20, 20), 30, 0, None,
                    MazeGenerator.N, MazeGenerator.W,
                    MazeGenerator.E, MazeGenerator.S,
                )

            self.assertTrue(any(
                min(call.args[0], call.args[1]) == 10
                for call in wall_tiles.call_args_list
            ))
        finally:
            game_pygame.quit()

    def test_graphical_shop_returns_selected_offer(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        offers = roll_shop_offers(random.Random(11), 100, 1)
        buttons = [
            game_pygame.Rect(20 + index * 100, 20, 90, 40)
            for index in range(5)
        ]
        click = game_pygame.event.Event(
            game_pygame.MOUSEBUTTONUP,
            {"pos": buttons[2].center, "button": 1}
        )
        with (
            patch.object(
                a_maze_ing.GAME_UI, "draw_shop_popup",
                return_value=buttons
            ),
            patch.object(game_pygame.display, "flip"),
            patch.object(game_pygame.event, "wait", return_value=click),
        ):
            result = a_maze_ing.graphical_shop_popup(
                game_pygame.Surface((800, 720)), offers, 100,
                0, 0, (), set(), "traveler", 5, True
            )

        self.assertEqual(result, (2, False))

    def test_graphical_shop_popup_can_request_a_stock_refresh(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        offers = roll_shop_offers(random.Random(11), 100, 1)
        buttons = [
            game_pygame.Rect(20 + index * 100, 20, 90, 40)
            for index in range(5)
        ]
        click = game_pygame.event.Event(
            game_pygame.MOUSEBUTTONUP,
            {"pos": buttons[3].center, "button": 1}
        )
        with (
            patch.object(
                a_maze_ing.GAME_UI, "draw_shop_popup",
                return_value=buttons
            ),
            patch.object(game_pygame.display, "flip"),
            patch.object(game_pygame.event, "wait", return_value=click),
        ):
            result = a_maze_ing.graphical_shop_popup(
                game_pygame.Surface((800, 720)), offers, 100,
                0, 0, (), set(), "traveler", 5, True
            )

        self.assertEqual(result, (-1, False))

    def test_mouse_release_activates_graphical_dialogs(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((1100, 760))
            clock = Mock()
            clock.get_time.return_value = 0
            with (
                patch.object(game_pygame.display, "flip"),
                patch.object(a_maze_ing.GAME_UI, "text"),
            ):
                chest_buttons = a_maze_ing.GAME_UI.draw_treasure_popup(
                    screen, "COFFRE ANCIEN", ["Ouvrir ?"],
                    ["OUVRIR", "PLUS TARD"]
                )
                chest_click = game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONUP,
                    {"pos": chest_buttons[0].center, "button": 1}
                )
                with patch.object(
                        game_pygame.event, "wait",
                        return_value=chest_click):
                    self.assertEqual(
                        a_maze_ing.graphical_treasure_popup(
                            screen, clock, "COFFRE ANCIEN", ["Ouvrir ?"],
                            ["OUVRIR", "PLUS TARD"], 1
                        ),
                        0
                    )
                clock.tick.assert_not_called()

                reward_buttons = a_maze_ing.GAME_UI.draw_treasure_popup(
                    screen, "TRESOR DECOUVERT", ["+5 CREDITS"],
                    ["CONTINUER"], opened=True
                )
                reward_click = game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONUP,
                    {"pos": reward_buttons[0].center, "button": 1}
                )
                with patch.object(
                        game_pygame.event, "wait",
                        return_value=reward_click):
                    self.assertEqual(
                        a_maze_ing.graphical_treasure_popup(
                            screen, clock, "TRESOR DECOUVERT",
                            ["+5 CREDITS"], ["CONTINUER"], 0, opened=True
                        ),
                        0
                    )

                inventory_buttons = (
                    a_maze_ing.GAME_UI.draw_inventory_popup(screen, 2, 1)
                )
                inventory_click = game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONUP,
                    {"pos": inventory_buttons[0].center, "button": 1}
                )
                with patch.object(
                        game_pygame.event, "wait",
                        return_value=inventory_click):
                    self.assertEqual(
                        a_maze_ing.graphical_inventory_popup(screen, 2, 1),
                        "potion"
                    )

                backpack_item = EquipmentItem(
                    "weapon_rare", "LAME DU GARDIEN", "weapon",
                    RARE, 2, "focus", 1, "brume"
                )
                equip_key = game_pygame.event.Event(
                    game_pygame.KEYDOWN, {"key": game_pygame.K_e}
                )
                with patch.object(
                        game_pygame.event, "wait", return_value=equip_key):
                    self.assertEqual(
                        a_maze_ing.graphical_inventory_popup(
                            screen, 2, 1, credits=7,
                            backpack_items=[backpack_item]
                        ),
                        "equip:0"
                    )

                discard_key = game_pygame.event.Event(
                    game_pygame.KEYDOWN, {"key": game_pygame.K_d}
                )
                with patch.object(
                        game_pygame.event, "wait",
                        return_value=discard_key):
                    self.assertEqual(
                        a_maze_ing.graphical_inventory_popup(
                            screen, 2, 1, backpack_items=[backpack_item]
                        ),
                        "discard:0"
                    )

            menu_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONUP,
                {"pos": (550, 346), "button": 1}
            )
            with (
                patch.object(game_pygame.event, "get",
                             return_value=[menu_click]),
                patch.object(game_pygame.display, "flip"),
                patch.object(a_maze_ing.GAME_UI, "draw_menu_background"),
                patch.object(a_maze_ing.GAME_UI, "draw_panel"),
                patch.object(a_maze_ing.GAME_UI, "draw_button"),
                patch.object(menu_screens, "draw_text"),
            ):
                self.assertEqual(
                    a_maze_ing.graphical_pause_menu(screen, clock),
                    "resume"
                )

            attack_buttons = [
                game_pygame.Rect(20 + index * 100, 20, 80, 40)
                for index in range(5)
            ]
            attack_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": attack_buttons[1].center, "button": 1}
            )
            with (
                patch.object(battle_screens, "draw_graphical_maze"),
                patch.object(
                    a_maze_ing.GAME_UI, "draw_battle_scene",
                    return_value=attack_buttons
                ) as battle_ui,
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             return_value=attack_click),
            ):
                self.assertEqual(
                    a_maze_ing.choose_battle_attack(
                        screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                        1, "GARDIEN", 4, 4, 5, 5, 1, 1, 0, 10, False, [],
                        set(), 0.0
                    ),
                    (2, False)
                )
            self.assertEqual(
                battle_ui.call_args.kwargs["command_icons"],
                {index + 1: icon
                 for index, icon in enumerate(ATTACK_ICONS)}
            )

            battle_buttons = [
                game_pygame.Rect(20 + index * 100, 80, 80, 40)
                for index in range(4)
            ]
            tactics_click = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": battle_buttons[3].center, "button": 1}
            )
            rng = Mock()
            rng.randint.return_value = 5
            rng.random.return_value = 0.1
            rng.choice.side_effect = lambda choices: choices[0]
            with (
                patch.object(combat_scene, "draw_graphical_maze"),
                patch.object(a_maze_ing.GAME_UI, "draw_battle_scene",
                             return_value=battle_buttons),
                patch.object(battle_screens, "draw_action_menu",
                             return_value="3"),
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             return_value=tactics_click),
            ):
                result = a_maze_ing.run_graphical_combat(
                    screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                    1, 5, 5, 1, 1, 0, rng, clock, [], set(), 0.0
                )
            self.assertEqual(result[-1], "fled")
        finally:
            game_pygame.quit()

    def test_attack_button_responds_on_press_and_waits_for_move_selection(
            self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        try:
            screen = game_pygame.Surface((800, 720))
            clock = game_pygame.time.Clock()
            monster = SimpleNamespace(
                name="CIBLE", key="cible", rare=False, credit_bonus=0,
                affinity="neutral",
                roll_health=Mock(return_value=20),
            )
            main_buttons = [
                game_pygame.Rect(40, 40, 30, 30),
                game_pygame.Rect(200, 40, 30, 30),
                game_pygame.Rect(240, 40, 30, 30),
                game_pygame.Rect(280, 40, 30, 30),
            ]
            attack_buttons = [
                game_pygame.Rect(40, 40, 30, 30),
                game_pygame.Rect(100, 100, 30, 30),
                game_pygame.Rect(150, 150, 30, 30),
                game_pygame.Rect(200, 200, 30, 30),
                game_pygame.Rect(250, 250, 30, 30),
            ]
            open_attack_down = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": main_buttons[0].center, "button": 1},
            )
            choose_move_down = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": attack_buttons[1].center, "button": 1},
            )
            quit_event = game_pygame.event.Event(game_pygame.QUIT)
            event_log: list[str] = []
            with (
                patch.object(combat_scene, "monster_for_encounter",
                             return_value=monster),
                patch.object(combat_scene, "map_monster_sprite",
                             return_value=None),
                patch.object(combat_scene, "draw_graphical_maze"),
                patch.object(battle_screens, "draw_graphical_maze"),
                patch.object(
                    a_maze_ing.GAME_UI, "draw_battle_scene",
                    side_effect=[
                        main_buttons, attack_buttons, main_buttons,
                    ],
                ),
                patch.object(a_maze_ing.AUDIO, "play_event"),
                patch.object(game_pygame.display, "flip"),
                patch.object(
                    game_pygame.event, "wait",
                    side_effect=[
                        open_attack_down, choose_move_down, quit_event,
                    ],
                ),
            ):
                a_maze_ing.run_graphical_combat(
                    screen, [[]], (0, 0), (0, 0), (0, 0), set(), set(),
                    1, 5, 5, 1, 1, 0, random.Random(1), clock, event_log,
                    set(), 0.0,
                )

            selected_move = a_maze_ing.ATTACK_MOVES[1][0]
            self.assertTrue(any(
                line.startswith(selected_move + ":") for line in event_log
            ))
        finally:
            game_pygame.quit()

    def test_inventory_grid_supports_double_click_and_drag_equip(self) -> None:
        if game_pygame is None:
            self.skipTest("Pygame CE is not installed")
        game_pygame.init()
        game_pygame.font.init()
        a_maze_ing.GAME_UI._fonts.clear()
        try:
            screen = game_pygame.Surface((800, 720))
            item = EquipmentItem(
                "armor_rare", "CUIRASSE DES BRUMES", "armor",
                RARE, 2, "ward", 1, "brume"
            )
            a_maze_ing.GAME_UI.draw_inventory_popup(
                screen, 2, 1, backpack_items=(item,), selected_index=0
            )
            self.assertEqual(len(a_maze_ing.GAME_UI._inventory_rows), 24)
            self.assertEqual(
                [slot for slot, _ in
                 a_maze_ing.GAME_UI._inventory_equipment_slots],
                ["armor", "weapon"]
            )
            item_slot = a_maze_ing.GAME_UI._inventory_rows[0][1]
            item_down = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONDOWN,
                {"pos": item_slot.center, "button": 1},
            )
            item_up = game_pygame.event.Event(
                game_pygame.MOUSEBUTTONUP,
                {"pos": item_slot.center, "button": 1},
            )
            with (
                patch.object(game_pygame.display, "flip"),
                patch.object(
                    game_pygame.event, "wait",
                    side_effect=[item_down, item_up, item_down, item_up],
                ),
                patch.object(
                    popup_screens.time, "monotonic",
                    side_effect=[10.0, 10.1],
                ),
            ):
                self.assertEqual(
                    a_maze_ing.graphical_inventory_popup(
                        screen, 2, 1, backpack_items=[item]
                    ),
                    "equip:0"
                )

            weapon_item = EquipmentItem(
                "weapon_rare", "LAME DU GARDIEN", "weapon",
                RARE, 2, "focus", 1, "brume"
            )
            a_maze_ing.GAME_UI.draw_inventory_popup(
                screen, 2, 1, backpack_items=(item, weapon_item),
                selected_index=0
            )
            first_cell = a_maze_ing.GAME_UI._inventory_rows[0][1]
            second_cell = a_maze_ing.GAME_UI._inventory_rows[1][1]
            reorder_events = [
                game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONDOWN,
                    {"pos": first_cell.center, "button": 1},
                ),
                game_pygame.event.Event(
                    game_pygame.MOUSEMOTION,
                    {"pos": second_cell.center, "rel": (1, 1),
                     "buttons": (1, 0, 0)},
                ),
                game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONUP,
                    {"pos": second_cell.center, "button": 1},
                ),
            ]
            with (
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             side_effect=reorder_events),
            ):
                self.assertEqual(
                    a_maze_ing.graphical_inventory_popup(
                        screen, 2, 1,
                        backpack_items=[item, weapon_item]
                    ),
                    "move:0:1"
                )

            a_maze_ing.GAME_UI.draw_inventory_popup(
                screen, 2, 1, backpack_items=(item,), selected_index=0
            )
            item_slot = a_maze_ing.GAME_UI._inventory_rows[0][1]
            armor_slot = a_maze_ing.GAME_UI._inventory_equipment_slots[0][1]
            drag_events = [
                game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONDOWN,
                    {"pos": item_slot.center, "button": 1},
                ),
                game_pygame.event.Event(
                    game_pygame.MOUSEMOTION,
                    {"pos": armor_slot.center, "rel": (1, 1),
                     "buttons": (1, 0, 0)},
                ),
                game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONUP,
                    {"pos": armor_slot.center, "button": 1},
                ),
            ]
            with (
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             side_effect=drag_events),
            ):
                self.assertEqual(
                    a_maze_ing.graphical_inventory_popup(
                        screen, 2, 1, backpack_items=[item]
                    ),
                    "equip:0"
                )

            a_maze_ing.GAME_UI.draw_inventory_popup(
                screen, 2, 1, armor=2, armor_name="CUIRASSE [RARE]"
            )
            armor_slot = a_maze_ing.GAME_UI._inventory_equipment_slots[0][1]
            empty_slot = a_maze_ing.GAME_UI._inventory_rows[0][1]
            unequip_events = [
                game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONDOWN,
                    {"pos": armor_slot.center, "button": 1},
                ),
                game_pygame.event.Event(
                    game_pygame.MOUSEMOTION,
                    {"pos": empty_slot.center, "rel": (1, 1),
                     "buttons": (1, 0, 0)},
                ),
                game_pygame.event.Event(
                    game_pygame.MOUSEBUTTONUP,
                    {"pos": empty_slot.center, "button": 1},
                ),
            ]
            with (
                patch.object(game_pygame.display, "flip"),
                patch.object(game_pygame.event, "wait",
                             side_effect=unequip_events),
            ):
                self.assertEqual(
                    a_maze_ing.graphical_inventory_popup(
                        screen, 2, 1, armor=2,
                        armor_name="CUIRASSE [RARE]"
                    ),
                    "unequip:armor"
                )
        finally:
            game_pygame.quit()


if __name__ == "__main__":
    unittest.main()
