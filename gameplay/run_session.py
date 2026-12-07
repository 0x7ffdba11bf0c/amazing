"""Graphical adventure run orchestration."""

from __future__ import annotations

import math
import random
import time
from datetime import datetime, timezone
from typing import Optional
from core.game_state import RunState
from dungeon.biomes import biome_for_floor, derive_subseed
from dungeon.events import (
    apply_event_effects,
    dungeon_feature_id,
    event_accept_label,
    random_dungeon_event,
    resolve_event_penalty,
    resolve_event_reward,
)
from dungeon.rooms import resolve_room_outcome
from entities.bosses import (
    apply_boss_phase,
    boss_health_for_floor,
    boss_for_biome,
    boss_phase_for_health,
)
from game_ui import PALETTE, THEME_ACCENTS
from inventory.equipment import enemy_poison_chance, regeneration_interval
from inventory.inventory import Inventory
from inventory.items import (
    equipment_effect_label,
    equipment_effect_for_name,
    equipment_set_for_name,
)
from gameplay.loot import (
    MERCHANT_TITLES,
    roll_chest_reward,
    roll_merchant_type,
)
from gameplay.modes import MODES, STORY_CHAPTERS, daily_seed, difficulty_level
from gameplay.campaign import (
    advance_campaign_floor,
    create_floor_overlay_avoiding_entities,
    generate_campaign_floor,
)
from progression.meta_progression import (
    award_boss_progress,
    award_story_completion,
    record_monster_discovery,
    starting_bonuses,
)
from maze_generator import Grid, Cell
from gameplay.classes import DEFAULT_CLASS_ID, get_character_class
from gameplay.abilities import available_combat_skill
from gameplay.affinities import damage_multiplier
from gameplay.combat import (
    ATTACKS,
    BATTLE_ENERGY_REGEN as BATTLE_ENERGY_REGEN,
    BATTLE_MAX_ENERGY,
    BATTLE_REST_RECOVERY,
    consume_first_hit_ward,
    enemy_intent_for_turn,
    recover_battle_energy,
    resolve_attack,
    resolve_damage,
    resolve_weapon_trait,
)
from gameplay.progression import (
    MAX_CHARACTER_LEVEL,
    SKILL_TREES,
    award_experience,
    boss_experience,
    experience_to_next_level,
    unlock_skill,
)
from gameplay.run_builds import (
    SYNERGIES,
    UPGRADES,
    apply_upgrade,
    build_effects,
    roll_upgrade_choices,
    run_attack_bonus,
    unlocked_synergies as activate_synergies,
)
from gameplay.status_effects import (
    StatusEffect,
    apply_status_effect,
    consume_action_block,
    create_status_effect,
    tick_status_effects,
)
from gameplay.monster_ai import (
    MONSTER_MOVE_INTERVAL_SECONDS,
    wander_monsters,
)
from gameplay.stats import (
    apply_character_level_up,
    apply_skill_effect,
    mitigate_damage,
)
from ui.screens.terminal import can_move, move_position
from ui.application import AUDIO, GAME_UI, pygame
from ui.screens.battle import (
    choose_battle_attack,
    choose_battle_command,
    draw_action_menu,
    show_boss_victory,
)
from ui.screens.common import draw_text, handle_window_resize
from ui.screens.maze import (
    draw_graphical_maze,
    reveal_event_map,
    reveal_nearby,
)
from ui.screens.menus import (
    choose_graphical_class,
    choose_graphical_skill,
    choose_graphical_upgrade,
    graphical_pause_menu,
    show_graphical_run_status,
)
from ui.screens.popups import (
    graphical_inventory_popup,
    graphical_shop,
    graphical_treasure_popup,
)
from core.app_services import (
    clear_active_run,
    load_app_settings,
    load_meta_progress,
    load_profile,
    restore_active_run,
    save_active_run,
    save_app_settings,
    save_meta_progress,
    save_profile,
    save_run_history,
    should_autosave_checkpoint,
    update_profile,
)
from core.events import append_game_log
from inventory.actions import (
    equip_backpack_item,
    equip_chest_item,
    roll_chest_item,
    stored_equipment,
    unequip_backpack_slot,
)
from ui.screens.menus import graphical_main_menu
from gameplay.combat_scene import play_battle_hit, run_graphical_combat
from gameplay.combat_scene import ATTACK_MOVES


def play_graphical_adventure(grid: Grid, entry: Cell, exit_: Cell,
                             pattern: set[Cell], seed: int) -> None:
    """Run the replayable, endless Pygame roguelite."""
    if pygame is None:
        print("Pygame n'est pas installe. Utilisez le mode terminal.")
        return

    pygame.init()
    pygame.key.set_repeat(180, 120)
    screen = pygame.display.set_mode((1100, 760), pygame.RESIZABLE)
    pygame.display.set_caption("A-Maze-ing | Infinite Maze")
    clock = pygame.time.Clock()
    height, width = len(grid), len(grid[0])
    profile = load_profile()
    meta_profile = load_meta_progress()

    def remember_monster(monster_key: str) -> None:
        updated, is_new = record_monster_discovery(
            meta_profile, monster_key
        )
        if not is_new:
            return
        meta_profile.clear()
        meta_profile.update(updated)
        save_meta_progress(meta_profile)

    settings = load_app_settings()
    AUDIO.initialize(settings)
    pending_mode: Optional[str] = None
    quit_game = False

    while not quit_game:
        mode = pending_mode
        pending_mode = None
        if mode is None:
            mode = graphical_main_menu(
                screen, clock, profile, settings, meta_profile
            )
        if mode == "quit":
            break
        active_slot = 1
        if ":" in mode:
            mode_name, slot_text = mode.rsplit(":", 1)
            try:
                active_slot = int(slot_text)
            except ValueError:
                continue
            mode = mode_name
        selected_class_id: Optional[str] = None
        cleared_features: set[str] = set()
        if mode in MODES:
            selected_class_id = choose_graphical_class(
                screen, clock, meta_profile
            )
            if selected_class_id == "quit":
                quit_game = True
                break
            if selected_class_id is None:
                continue
        if mode == "continue":
            GAME_UI.minimap_expanded = False
            saved_run = restore_active_run(active_slot)
            if saved_run is None:
                continue
            saved_state = RunState.from_snapshot(saved_run)
            grid = [list(row) for row in saved_state.grid]
            height, width = len(grid), len(grid[0])
            entry = saved_state.entry
            exit_ = saved_state.exit
            position = saved_state.position
            discovered = saved_state.discovered
            monsters = saved_state.monsters
            monster_sprite_origins = saved_state.monster_sprite_origins
            treasures = saved_state.treasures
            cleared_features = saved_state.cleared_features
            event_log = saved_state.event_log
            rng = saved_state.rng
            run_seed = saved_state.seed
            run_mode = saved_state.mode
            floor_base_size = saved_state.floor_base_size
            character_class_id = saved_state.character_class
            GAME_UI.player_class_key = character_class_id
            character_level = saved_state.character_level
            experience = saved_state.experience
            skill_points = saved_state.skill_points
            skill_ranks = saved_state.skill_ranks
            upgrade_ranks = saved_state.upgrade_ranks
            unlocked_synergy_keys = list(
                saved_state.unlocked_synergies
            )
            pending_levelups = saved_state.pending_levelups
            pending_upgrade_offers = list(
                saved_state.pending_upgrade_offers
            )
            level = saved_state.level
            health = saved_state.health
            max_health = saved_state.max_health
            potions = saved_state.potions
            bombs = saved_state.bombs
            armor = saved_state.armor
            equipment_armor = saved_state.equipment_armor
            weapon_damage = saved_state.weapon_damage
            armor_name = saved_state.armor_name
            weapon_name = saved_state.weapon_name
            backpack_items = list(saved_state.backpack_items)
            credits = saved_state.credits
            score = saved_state.score
            high_contrast = saved_state.high_contrast
            settings["high_contrast"] = high_contrast
            save_app_settings(settings)
            run_started_at = (
                time.monotonic() - saved_state.elapsed_seconds
            )
        elif mode in MODES:
            GAME_UI.minimap_expanded = False
            clear_active_run(active_slot)
            run_mode = mode
            character_class_id = selected_class_id or DEFAULT_CLASS_ID
            GAME_UI.player_class_key = character_class_id
            character_class = get_character_class(character_class_id)
            character_level = 1
            experience = 0
            skill_points = 0
            skill_ranks = {}
            upgrade_ranks = {}
            unlocked_synergy_keys = []
            pending_levelups = 0
            pending_upgrade_offers = []
            bonuses = starting_bonuses(meta_profile)
            run_seed = (
                daily_seed(datetime.now(timezone.utc).date())
                if mode == "daily"
                else random.SystemRandom().randrange(1, 2**31)
            )
            floor_base_size = max(20, width, height)
            generated_floor = generate_campaign_floor(
                run_seed, 1, floor_base_size, entry, run_mode
            )
            width = generated_floor.width
            height = generated_floor.height
            exit_ = generated_floor.exit
            grid = generated_floor.grid
            monsters = generated_floor.monsters
            monster_sprite_origins = {
                point: point for point in monsters
            }
            treasures = generated_floor.treasures
            rng = random.Random(run_seed * 7919)
            position = entry
            level = 1
            max_health = health = (
                character_class.max_health + bonuses["health"]
            )
            starting_inventory = Inventory(
                character_class.potions, character_class.bombs
            )
            starting_inventory = (
                starting_inventory.add_potions(bonuses["potions"])
                .add_bombs(bonuses["bombs"])
            )
            potions = starting_inventory.potions
            bombs = starting_inventory.bombs
            backpack_items = []
            armor = character_class.armor
            equipment_armor = character_class.armor
            armor_name = character_class.armor_name
            weapon_damage = character_class.weapon_damage
            weapon_name = character_class.weapon_name
            credits = score = 0
            high_contrast = settings["high_contrast"]
            event_log = ["Run commencee."]
            if run_mode == "story":
                event_log.append(STORY_CHAPTERS[0])
            run_started_at = time.monotonic()
        else:
            continue
        if mode != "continue":
            discovered = set()
            reveal_nearby(position, width, height, discovered)
            dungeon_overlay = generated_floor.overlay
        else:
            dungeon_overlay = create_floor_overlay_avoiding_entities(
                grid, entry, exit_, run_seed, level, monsters | treasures
            )
        running = True
        run_complete = False
        return_to_menu = False
        pause_in_combat = False
        boss_prompt_skipped = False

        def award_run_experience(amount: int, source: str) -> None:
            nonlocal character_level, experience, skill_points
            nonlocal max_health, health
            nonlocal pending_levelups
            effects = build_effects(
                upgrade_ranks, unlocked_synergy_keys
            )
            adjusted_amount = math.ceil(
                amount * (1 + effects.get("xp_bonus", 0.0))
            )
            previous_level = character_level
            character_level, experience, points_gained = award_experience(
                character_level, experience, adjusted_amount
            )
            skill_points += points_gained
            append_game_log(
                event_log, f"XP: +{adjusted_amount} ({source})."
            )
            levels_gained = character_level - previous_level
            if levels_gained:
                stats = apply_character_level_up({
                    "health": health,
                    "max_health": max_health,
                }, levels_gained)
                health = stats["health"]
                max_health = stats["max_health"]
                pending_levelups += levels_gained
                process_pending_levelups()
                append_game_log(
                    event_log,
                    f"Niveau de personnage {character_level}: "
                    f"+{levels_gained} PV max, "
                    f"+{points_gained} point(s) de talent."
                )

        def save_current_run() -> None:
            state = RunState(
                mode=run_mode,
                character_class=character_class_id,
                character_level=character_level,
                experience=experience,
                skill_points=skill_points,
                skill_ranks=skill_ranks,
                cleared_features=cleared_features,
                seed=run_seed,
                grid=grid,
                entry=entry,
                exit=exit_,
                position=position,
                discovered=discovered,
                monsters=monsters,
                monster_sprite_origins=monster_sprite_origins,
                treasures=treasures,
                level=level,
                health=health,
                max_health=max_health,
                potions=potions,
                bombs=bombs,
                armor=armor,
                equipment_armor=equipment_armor,
                weapon_damage=weapon_damage,
                armor_name=armor_name,
                weapon_name=weapon_name,
                credits=credits,
                score=score,
                high_contrast=high_contrast,
                event_log=event_log,
                elapsed_seconds=int(
                    time.monotonic() - run_started_at
                ),
                rng=rng,
                backpack_items=tuple(backpack_items),
                upgrade_ranks=upgrade_ranks,
                unlocked_synergies=tuple(unlocked_synergy_keys),
                pending_levelups=pending_levelups,
                pending_upgrade_offers=tuple(pending_upgrade_offers),
                floor_base_size=floor_base_size,
            )
            save_active_run(state.to_snapshot(), active_slot)

        def apply_run_upgrade(upgrade_key: str) -> None:
            nonlocal upgrade_ranks, unlocked_synergy_keys
            nonlocal max_health, health, armor
            previous_synergies = set(unlocked_synergy_keys)
            previous_effects = build_effects(
                upgrade_ranks, unlocked_synergy_keys
            )
            upgrade_ranks = apply_upgrade(upgrade_ranks, upgrade_key)
            unlocked_synergy_keys = list(activate_synergies(
                upgrade_ranks, unlocked_synergy_keys
            ))
            updated_effects = build_effects(
                upgrade_ranks, unlocked_synergy_keys
            )
            health_gain = int(
                updated_effects.get("max_health", 0.0)
                - previous_effects.get("max_health", 0.0)
            )
            armor_gain = int(
                updated_effects.get("armor", 0.0)
                - previous_effects.get("armor", 0.0)
            )
            max_health += health_gain
            health = min(max_health, health + health_gain)
            armor += armor_gain
            upgrade = UPGRADES[upgrade_key]
            append_game_log(
                event_log,
                f"AMELIORATION: {upgrade.name} "
                f"(rang {upgrade_ranks[upgrade_key]})."
            )
            new_synergies = set(unlocked_synergy_keys) - previous_synergies
            for synergy_key in sorted(new_synergies):
                append_game_log(
                    event_log,
                    f"SYNERGIE ACTIVE: {SYNERGIES[synergy_key].name}."
                )

        def process_pending_levelups() -> None:
            nonlocal pending_levelups, pending_upgrade_offers
            nonlocal running, quit_game
            while pending_levelups > 0:
                if not pending_upgrade_offers:
                    offers = roll_upgrade_choices(
                        rng, character_level, level, upgrade_ranks
                    )
                    pending_upgrade_offers = [
                        offer.key for offer in offers
                    ]
                offers = tuple(
                    UPGRADES[key] for key in pending_upgrade_offers
                )
                selected = choose_graphical_upgrade(
                    screen, character_level, offers, upgrade_ranks
                )
                if selected is None:
                    running = False
                    quit_game = True
                    save_current_run()
                    return
                apply_run_upgrade(selected)
                pending_levelups -= 1
                pending_upgrade_offers = []
                save_current_run()

        save_current_run()
        process_pending_levelups()
        next_monster_move_at = (
            time.monotonic() + MONSTER_MOVE_INTERVAL_SECONDS
        )

        while running:
            checkpoint_dirty = False
            pause_in_combat = False
            current_time = time.monotonic()
            if current_time >= next_monster_move_at:
                movement_tick = int(
                    max(0.0, current_time - run_started_at)
                    / MONSTER_MOVE_INTERVAL_SECONDS
                )
                movement_rng = random.Random(
                    run_seed * 7919 + level * 104729 + movement_tick
                )
                reserved_monster_cells = treasures | {entry, exit_}
                reserved_monster_cells.update(
                    event.position for event in dungeon_overlay.events
                )
                reserved_monster_cells.update(
                    room.position for room in dungeon_overlay.rooms
                )
                reserved_monster_cells.update(dungeon_overlay.secrets)
                if wander_monsters(
                    grid, monsters, position, discovered,
                    reserved_monster_cells, movement_rng,
                    monster_sprite_origins
                ):
                    checkpoint_dirty = True
                next_monster_move_at = (
                    current_time + MONSTER_MOVE_INTERVAL_SECONDS
                )
            update_profile(profile, score, level)
            draw_graphical_maze(
                screen, grid, entry, exit_, position, monsters, treasures,
                level, health, max_health, potions, bombs, credits,
                score, profile["best_score"], high_contrast, event_log,
                discovered, int(time.monotonic() - run_started_at),
                armor=armor, weapon_damage=weapon_damage,
                armor_name=armor_name, weapon_name=weapon_name,
                dungeon_overlay=dungeon_overlay,
                character_level=character_level,
                experience=experience,
                monster_sprite_origins=monster_sprite_origins
            )
            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    quit_game = True
                elif event.type == pygame.VIDEORESIZE:
                    screen = pygame.display.set_mode(
                        (max(800, event.w), max(720, event.h)),
                        pygame.RESIZABLE
                    )
                elif event.type == pygame.KEYDOWN:
                    key = pygame.key.name(event.key).lower()
                    movement_keys = {
                        "w", "a", "s", "d", "up", "down", "left", "right"
                    }
                    if (getattr(event, "repeat", False)
                            and key not in movement_keys):
                        continue
                    if key == "m":
                        GAME_UI.minimap_expanded = (
                            not GAME_UI.minimap_expanded
                        )
                    elif key == "tab":
                        character_class = get_character_class(
                            character_class_id
                        )
                        run_effects = build_effects(
                            upgrade_ranks, unlocked_synergy_keys
                        )
                        if character_level < MAX_CHARACTER_LEVEL:
                            next_level_xp = experience_to_next_level(
                                character_level
                            )
                            xp_progress = (
                                f"{experience}/{next_level_xp} XP "
                                f"({experience * 100 // next_level_xp}%)"
                            )
                        else:
                            xp_progress = "NIVEAU MAXIMUM"
                        backpack_summary = (
                            ", ".join(
                                item.display_name for item in backpack_items
                            ) or "vide"
                        )
                        armor_trait = (
                            equipment_effect_label(armor_name) or "aucun"
                        )
                        weapon_trait = (
                            equipment_effect_label(weapon_name) or "aucun"
                        )
                        status_lines = [
                            "STATISTIQUES",
                            f"Classe: {character_class.name} | "
                            f"Affinite: {character_class.affinity}",
                            f"Etage: {level} | Mode: {run_mode} | "
                            f"Score: {score}",
                            f"PV: {health}/{max_health} | "
                            f"Armure: {armor} ({armor_name}) | "
                            f"Arme: +{weapon_damage} ({weapon_name})",
                            f"Traits equipes: armure "
                            f"{armor_trait} | arme {weapon_trait}",
                            f"Ressources: {credits} credits | "
                            f"{potions} potions | {bombs} bombes | "
                            f"{len(backpack_items)} objets dans le sac: "
                            f"{backpack_summary}",
                            "PROGRESSION",
                            f"Niveau: {character_level}/"
                            f"{MAX_CHARACTER_LEVEL} | XP: {xp_progress}",
                            f"Points de talent disponibles: {skill_points}",
                            "Talents de classe debloques:",
                        ]
                        skill_definitions = {
                            skill.key: skill
                            for skill in SKILL_TREES[character_class_id]
                        }
                        unlocked_skills = [
                            skill_definitions[key]
                            for key in skill_ranks
                            if key in skill_definitions
                        ]
                        status_lines.extend(
                            f"- {skill.name}: {skill.stat} +{skill.amount}"
                            for skill in unlocked_skills
                        )
                        if not unlocked_skills:
                            status_lines.append("- Aucun talent debloque.")
                        damage_bonuses = (
                            int(run_effects.get("damage_bonus", 0)),
                            int(run_effects.get("magic_damage_bonus", 0)),
                            int(run_effects.get("elemental_bonus", 0)),
                            int(run_effects.get("boss_damage_bonus", 0)),
                        )
                        critical_bonus = (
                            run_effects.get("critical_chance", 0) * 100,
                            run_effects.get("critical_damage", 0) * 100,
                        )
                        defense_bonus = (
                            int(run_effects.get("max_health", 0)),
                            int(run_effects.get("armor", 0)),
                            int(run_effects.get("first_hit_ward", 0)),
                        )
                        situational_bonus = (
                            int(run_effects.get("low_health_damage", 0)),
                            int(run_effects.get("boss_credit_bonus", 0)),
                        )
                        resource_bonus = (
                            int(run_effects.get("heal_bonus", 0)),
                            int(run_effects.get("energy_discount", 0)),
                            int(run_effects.get("skill_energy_refund", 0)),
                        )
                        reward_bonus = (
                            run_effects.get("xp_bonus", 0) * 100,
                            int(run_effects.get("credit_bonus", 0)),
                            run_effects.get("status_chance_bonus", 0) * 100,
                        )
                        status_lines.extend([
                            "BONUS CUMULES DU BUILD",
                            "Degats +%d | Sorts +%d | Element +%d | Boss +%d"
                            % damage_bonuses,
                            "Critique %.0f%% chance | degats +%.0f%%"
                            % critical_bonus,
                            "Defense +%d PV max, +%d armure | Voiles: %d"
                            % defense_bonus,
                            "PV bas +%d degats | boss +%d credits"
                            % situational_bonus,
                            "Ressources: potion +%d PV | sorts -%d EN | "
                            "retour +%d EN" % resource_bonus,
                            "Recompenses: XP +%.0f%% | credits +%d | "
                            "effets +%.0f%%" % reward_bonus,
                            "AMELIORATIONS ACQUISES",
                        ])
                        if upgrade_ranks:
                            for key, rank in sorted(
                                    upgrade_ranks.items(),
                                    key=lambda item: UPGRADES[item[0]].name):
                                upgrade = UPGRADES[key]
                                status_lines.append(
                                    f"- {upgrade.name} "
                                    f"{rank}/{upgrade.maximum_rank}: "
                                    f"{upgrade.description}"
                                )
                        else:
                            status_lines.append("- Aucune amelioration.")
                        status_lines.append("SYNERGIES ACTIVEES")
                        if unlocked_synergy_keys:
                            for key in unlocked_synergy_keys:
                                synergy = SYNERGIES[key]
                                status_lines.append(
                                    f"- {synergy.name}: {synergy.description}"
                                )
                        else:
                            status_lines.append("- Aucune synergie active.")
                        pause_started_at = time.monotonic()
                        if not show_graphical_run_status(
                                screen, clock, status_lines):
                            running = False
                            quit_game = True
                        run_started_at += (
                            time.monotonic() - pause_started_at
                        )
                    elif key == "escape" and GAME_UI.minimap_expanded:
                        GAME_UI.minimap_expanded = False
                    elif key == "escape":
                        pause_started_at = time.monotonic()
                        pause_action = graphical_pause_menu(screen, clock)
                        run_started_at += (
                            time.monotonic() - pause_started_at
                        )
                        if pause_action == "menu":
                            running = False
                            return_to_menu = True
                        elif pause_action == "quit":
                            running = False
                            quit_game = True
                    elif key == "i":
                        inventory_action = graphical_inventory_popup(
                            screen, potions, bombs, armor, weapon_damage,
                            armor_name, weapon_name, credits,
                            backpack_items
                        )
                        if inventory_action is None:
                            running = False
                            quit_game = True
                        elif inventory_action == "potion":
                            if health >= max_health:
                                append_game_log(
                                    event_log,
                                    "PV deja au maximum; potion conservee."
                                )
                            else:
                                potions = (
                                    Inventory(potions, bombs)
                                    .consume_potion().potions
                                )
                                previous_health = health
                                healing = 3 + int(build_effects(
                                    upgrade_ranks, unlocked_synergy_keys
                                ).get("heal_bonus", 0.0))
                                health = min(max_health, health + healing)
                                healed = health - previous_health
                                append_game_log(
                                    event_log, f"Potion: +{healed} PV."
                                )
                                checkpoint_dirty = True
                        elif inventory_action.startswith("equip:"):
                            item_index = int(
                                inventory_action.partition(":")[2]
                            )
                            equipped_item = (
                                backpack_items[item_index]
                                if 0 <= item_index < len(backpack_items)
                                else None
                            )
                            (armor, armor_name, weapon_damage, weapon_name,
                             backpack_items, message) = equip_backpack_item(
                                item_index, armor, armor_name,
                                weapon_damage, weapon_name, backpack_items,
                                armor_bonus=armor - equipment_armor
                            )
                            if (equipped_item is not None
                                    and equipped_item.slot == "armor"):
                                equipment_armor = equipped_item.stat_value
                            append_game_log(event_log, message)
                            checkpoint_dirty = True
                        elif inventory_action.startswith("unequip:"):
                            slot = inventory_action.partition(":")[2]
                            if len(backpack_items) >= (
                                    Inventory().backpack_capacity):
                                append_game_log(
                                    event_log,
                                    "Sac plein: impossible de ranger "
                                    "l'equipement."
                                )
                            else:
                                unequipped_armor = (
                                    slot == "armor"
                                    and armor_name != "AUCUNE"
                                )
                                (
                                    armor, armor_name, weapon_damage,
                                    weapon_name, backpack_items, message
                                ) = unequip_backpack_slot(
                                    slot, armor, armor_name, weapon_damage,
                                    weapon_name, backpack_items,
                                    armor_bonus=armor - equipment_armor
                                )
                                if unequipped_armor:
                                    equipment_armor = 0
                                append_game_log(event_log, message)
                                checkpoint_dirty = True
                        elif inventory_action.startswith("move:"):
                            _, source_text, target_text = (
                                inventory_action.split(":")
                            )
                            source_index = int(source_text)
                            target_index = int(target_text)
                            if (0 <= source_index < len(backpack_items)
                                    and 0 <= target_index
                                    < len(backpack_items)):
                                moved_item = backpack_items.pop(source_index)
                                backpack_items.insert(target_index, moved_item)
                                checkpoint_dirty = True
                        elif inventory_action.startswith("discard:"):
                            item_index = int(
                                inventory_action.partition(":")[2]
                            )
                            if 0 <= item_index < len(backpack_items):
                                discarded = backpack_items.pop(item_index)
                                append_game_log(
                                    event_log,
                                    f"Abandonne: {discarded.display_name}."
                                )
                                checkpoint_dirty = True
                    elif key == "c":
                        high_contrast = not high_contrast
                        settings["high_contrast"] = high_contrast
                        save_app_settings(settings)
                        checkpoint_dirty = True
                    elif key == "t":
                        selected_skill = choose_graphical_skill(
                            screen, clock, character_class_id,
                            character_level, experience,
                            skill_ranks, skill_points
                        )
                        if selected_skill == "quit":
                            running = False
                            quit_game = True
                        elif selected_skill is not None:
                            (skill_ranks, skill_points, skill) = unlock_skill(
                                character_class_id, skill_ranks,
                                character_level, skill_points, selected_skill
                            )
                            stats = apply_skill_effect({
                                "health": health,
                                "max_health": max_health,
                                "armor": armor,
                                "weapon_damage": weapon_damage,
                                "potions": potions,
                                "bombs": bombs,
                            }, skill)
                            health = stats["health"]
                            max_health = stats["max_health"]
                            armor = stats["armor"]
                            weapon_damage = stats["weapon_damage"]
                            potions = stats["potions"]
                            bombs = stats["bombs"]
                            append_game_log(
                                event_log,
                                f"TALENT: {skill.name} debloque."
                            )
                            checkpoint_dirty = True
                    elif key in ("h", "2") and potions > 0:
                        if health >= max_health:
                            append_game_log(
                                event_log,
                                "PV deja au maximum; potion conservee."
                            )
                        else:
                            potions = (
                                Inventory(potions, bombs)
                                .consume_potion().potions
                            )
                            previous_health = health
                            healing = 3 + int(build_effects(
                                upgrade_ranks, unlocked_synergy_keys
                            ).get("heal_bonus", 0.0))
                            health = min(max_health, health + healing)
                            healed = health - previous_health
                            append_game_log(
                                event_log, f"Potion: +{healed} PV."
                            )
                            checkpoint_dirty = True
                    else:
                        directions = {
                            "w": "N", "up": "N", "d": "E", "right": "E",
                            "s": "S", "down": "S", "a": "W", "left": "W",
                        }
                        direction = directions.get(key)
                        if direction and can_move(grid, position, direction):
                            position = move_position(position, direction)
                            checkpoint_dirty = True
                            reveal_nearby(
                                position, width, height, discovered
                            )
                            score += 1
                            floor_event = next((
                                event for event in dungeon_overlay.events
                                if event.position == position
                            ), None)
                            if floor_event is not None:
                                feature_id = dungeon_feature_id(
                                    "event", level, floor_event.position
                                )
                                if feature_id not in cleared_features:
                                    options = []
                                    if floor_event.key == "traveler":
                                        options = [
                                            (
                                                "OUVRIR LA BOUTIQUE",
                                                "trade"
                                            ),
                                            ("PARTIR", "decline"),
                                        ]
                                    else:
                                        options = [
                                            (
                                                event_accept_label(
                                                    floor_event.key,
                                                    potions, bombs,
                                                    health=health,
                                                    max_health=max_health,
                                                    credits=credits
                                                ),
                                                "accept"
                                            ),
                                            ("IGNORER", "decline")
                                        ]
                                    choice = draw_action_menu(
                                        screen, clock, floor_event.title,
                                        floor_event.description,
                                        options,
                                        event_key=floor_event.key
                                    )
                                    if choice == "quit":
                                        running = False
                                        quit_game = True
                                    else:
                                        previous_health = health
                                        previous_credits = credits
                                        previous_potions = potions
                                        previous_bombs = bombs
                                        if choice == "trade":
                                            merchant_type = roll_merchant_type(
                                                rng, level
                                            )
                                            merchant_title = (
                                                MERCHANT_TITLES[merchant_type]
                                            )
                                            append_game_log(
                                                event_log,
                                                f"Marchand: {merchant_title}."
                                            )
                                            (credits, potions, bombs,
                                             backpack_items, purchases,
                                             shop_quit) = graphical_shop(
                                                screen, rng,
                                                difficulty_level(
                                                    run_mode, level
                                                ),
                                                credits, potions, bombs,
                                                backpack_items,
                                                merchant_type
                                            )
                                            if shop_quit:
                                                running = False
                                                quit_game = True
                                            event_reward = (
                                                resolve_event_reward(
                                                    floor_event.key, False
                                                )
                                            )
                                            event_penalty = (
                                                resolve_event_penalty(
                                                    floor_event.key, False
                                                )
                                            )
                                            event_result = (
                                                "visite boutique"
                                                if not purchases
                                                else "achats: "
                                                + ", ".join(purchases)
                                            )
                                        else:
                                            event_reward = (
                                                resolve_event_reward(
                                                    floor_event.key,
                                                    choice == "accept"
                                                )
                                            )
                                            event_penalty = (
                                                resolve_event_penalty(
                                                    floor_event.key,
                                                    choice == "accept"
                                                )
                                            )
                                            event_result = (
                                                "accepte"
                                                if choice == "accept"
                                                else "ignore"
                                            )
                                        health, credits, potions, bombs = (
                                            apply_event_effects(
                                                health, max_health,
                                                credits, potions, bombs,
                                                event_reward, event_penalty
                                            )
                                        )
                                        map_reveal = (
                                            reveal_event_map(
                                                grid, position, exit_,
                                                discovered, event_reward
                                            )
                                            if choice == "accept"
                                            else None
                                        )
                                        if event_reward.experience:
                                            award_run_experience(
                                                event_reward.experience,
                                                "evenement"
                                            )
                                        changes = (
                                            (health - previous_health, "PV"),
                                            (
                                                credits - previous_credits,
                                                "credits"
                                            ),
                                            (
                                                potions - previous_potions,
                                                "potions"
                                            ),
                                            (
                                                bombs - previous_bombs,
                                                "bombes"
                                            ),
                                        )
                                        details = [
                                            f"{delta:+d} {label}"
                                            for delta, label in changes
                                            if delta
                                        ]
                                        if event_reward.experience:
                                            details.append(
                                                f"+{event_reward.experience} "
                                                "XP"
                                            )
                                        if map_reveal:
                                            details.append(map_reveal)
                                        details_text = (
                                            ", ".join(details)
                                            or "sans changement"
                                        )
                                        event_message = (
                                            f"Evenement {floor_event.title}: "
                                            f"{event_result} "
                                            f"({details_text})."
                                        )
                                        append_game_log(
                                            event_log, event_message
                                        )
                                        cleared_features.add(feature_id)
                                        checkpoint_dirty = True
                            room_marker = next((
                                room for room in dungeon_overlay.rooms
                                if room.position == position
                            ), None)
                            if room_marker is not None:
                                feature_id = dungeon_feature_id(
                                    "room", level, room_marker.position
                                )
                                if feature_id not in cleared_features:
                                    room_titles = {
                                        "sanctuary": "SANCTUAIRE",
                                        "armory": "ARMURERIE",
                                        "observatory": "OBSERVATOIRE",
                                    }
                                    room_descriptions = {
                                        "sanctuary": (
                                            "Les runes offrent un court "
                                            "repos ou une meditation."
                                        ),
                                        "armory": (
                                            "Des provisions ont ete "
                                            "abandonnees dans les racks."
                                        ),
                                        "observatory": (
                                            "Les lentilles revelent des "
                                            "secrets sur cet etage."
                                        ),
                                    }
                                    if room_marker.kind == "sanctuary":
                                        room_options = (
                                            [("SE REPOSER (+2 PV)", "rest")]
                                            if health < max_health else
                                            [("MEDITER (+8 XP)", "meditate")]
                                        )
                                    elif room_marker.kind == "armory":
                                        room_options = []
                                        if potions < 5:
                                            room_options.append(
                                                (
                                                    "PRENDRE UNE POTION",
                                                    "potion"
                                                )
                                            )
                                        if bombs < 5:
                                            room_options.append(
                                                ("PRENDRE UNE BOMBE", "bomb")
                                            )
                                        if not room_options:
                                            room_options.append(
                                                (
                                                    "RECUPERER 3 CREDITS",
                                                    "credits"
                                                )
                                            )
                                    else:
                                        room_options = [
                                            ("ETUDIER (+12 XP)", "study"),
                                            ("REVELER LA CARTE", "reveal"),
                                        ]
                                    room_options.append(("PARTIR", "leave"))
                                    room_choice = draw_action_menu(
                                        screen, clock,
                                        room_titles[room_marker.kind],
                                        room_descriptions[room_marker.kind],
                                        room_options
                                    )
                                    if room_choice == "quit":
                                        running = False
                                        quit_game = True
                                    else:
                                        outcome = resolve_room_outcome(
                                            room_marker.kind, room_choice
                                        )
                                        previous_health = health
                                        previous_credits = credits
                                        previous_potions = potions
                                        previous_bombs = bombs
                                        health = min(
                                            max_health,
                                            health + outcome.health
                                        )
                                        credits += outcome.credits
                                        supplies = Inventory(
                                            potions, bombs
                                        ).add_potions(
                                            outcome.potions
                                        ).add_bombs(outcome.bombs)
                                        potions, bombs = (
                                            supplies.potions,
                                            supplies.bombs
                                        )
                                        if outcome.experience:
                                            award_run_experience(
                                                outcome.experience, "salle"
                                            )
                                        if outcome.reveal_map:
                                            discovered.update(
                                                (x, y)
                                                for y in range(len(grid))
                                                for x in range(len(grid[0]))
                                            )
                                        room_changes = [
                                            (health - previous_health, "PV"),
                                            (
                                                credits - previous_credits,
                                                "credits"
                                            ),
                                            (
                                                potions - previous_potions,
                                                "potions"
                                            ),
                                            (
                                                bombs - previous_bombs,
                                                "bombes"
                                            ),
                                        ]
                                        room_details = [
                                            f"{delta:+d} {label}"
                                            for delta, label in room_changes
                                            if delta
                                        ]
                                        if outcome.experience:
                                            room_details.append(
                                                f"+{outcome.experience} XP"
                                            )
                                        if outcome.reveal_map:
                                            room_details.append(
                                                "carte revelee"
                                            )
                                        room_summary = (
                                            " ".join(room_details)
                                            or "sans effet"
                                        )
                                        room_title = room_titles[
                                            room_marker.kind
                                        ]
                                        append_game_log(
                                            event_log,
                                            f"Salle {room_title}: "
                                            f"{room_choice} "
                                            f"({room_summary})."
                                        )
                                        cleared_features.add(feature_id)
                                        checkpoint_dirty = True
                            secret_position = next((
                                secret for secret in dungeon_overlay.secrets
                                if secret == position
                            ), None)
                            if secret_position is not None:
                                feature_id = dungeon_feature_id(
                                    "secret", level, secret_position
                                )
                                if feature_id not in cleared_features:
                                    secret_rng = random.Random(derive_subseed(
                                        run_seed, level,
                                        "secret:"
                                        f"{secret_position[0]}:"
                                        f"{secret_position[1]}"
                                    ))
                                    secret_event = random_dungeon_event(
                                        secret_rng,
                                        biome_for_floor(run_seed, level),
                                    )
                                    secret_key = str(secret_event["key"])
                                    secret_title = str(secret_event["title"])
                                    secret_description = str(
                                        secret_event["description"]
                                    )
                                    choice = draw_action_menu(
                                        screen, clock, secret_title,
                                        secret_description,
                                        [
                                            (
                                                event_accept_label(
                                                    secret_key, potions, bombs
                                                ),
                                                "accept"
                                            ),
                                            ("REFERMER", "decline"),
                                        ],
                                        event_key=f"secret_{secret_key}"
                                    )
                                    if choice == "quit":
                                        running = False
                                        quit_game = True
                                    else:
                                        accepted = choice == "accept"
                                        previous_health = health
                                        previous_credits = credits
                                        previous_potions = potions
                                        previous_bombs = bombs
                                        secret_reward = resolve_event_reward(
                                            secret_key, accepted
                                        )
                                        secret_penalty = resolve_event_penalty(
                                            secret_key, accepted
                                        )
                                        health, credits, potions, bombs = (
                                            apply_event_effects(
                                                health, max_health,
                                                credits, potions, bombs,
                                                secret_reward, secret_penalty
                                            )
                                        )
                                        map_reveal = (
                                            reveal_event_map(
                                                grid, position, exit_,
                                                discovered, secret_reward
                                            )
                                            if accepted else None
                                        )
                                        if secret_reward.experience:
                                            award_run_experience(
                                                secret_reward.experience,
                                                "cache"
                                            )
                                        secret_changes = [
                                            (health - previous_health, "PV"),
                                            (
                                                credits - previous_credits,
                                                "credits"
                                            ),
                                            (
                                                potions - previous_potions,
                                                "potions"
                                            ),
                                            (
                                                bombs - previous_bombs,
                                                "bombes"
                                            ),
                                        ]
                                        secret_details = [
                                            f"{delta:+d} {label}"
                                            for delta, label in secret_changes
                                            if delta
                                        ]
                                        if secret_reward.experience:
                                            secret_details.append(
                                                f"+{secret_reward.experience} "
                                                "XP"
                                            )
                                        if map_reveal:
                                            secret_details.append(map_reveal)
                                        secret_result = (
                                            "acceptee" if accepted else
                                            "ignoree"
                                        )
                                        secret_summary = (
                                            " ".join(secret_details)
                                            or "sans effet"
                                        )
                                        append_game_log(
                                            event_log,
                                            f"Cache {secret_title}: "
                                            f"{secret_result} "
                                            f"({secret_summary})."
                                        )
                                        cleared_features.add(feature_id)
                                        checkpoint_dirty = True
                            if position in monsters:
                                append_game_log(
                                    event_log, "Combat: monstre engage."
                                )
                                combat_xp_reward: list[int] = []
                                (survived, health, potions, bombs,
                                 credits, combat_result) = (
                                    run_graphical_combat(
                                        screen, grid, entry, exit_, position,
                                        monsters, treasures, level, health,
                                        max_health, potions, bombs, credits,
                                        rng, clock, event_log, discovered,
                                        run_started_at, armor=armor,
                                        weapon_damage=weapon_damage,
                                        biome_key=dungeon_overlay.biome.key,
                                        run_mode=run_mode,
                                        armor_name=armor_name,
                                        weapon_name=weapon_name,
                                        monster_sprite_origins=(
                                            monster_sprite_origins
                                        ),
                                        on_monster_discovered=remember_monster,
                                        character_class_id=character_class_id,
                                        character_level=character_level,
                                        skill_ranks=skill_ranks,
                                        on_monster_defeated=(
                                            combat_xp_reward.append
                                        ),
                                        run_effects=build_effects(
                                            upgrade_ranks,
                                            unlocked_synergy_keys
                                        ),
                                    )
                                )
                                if combat_result == "menu":
                                    running = False
                                    return_to_menu = True
                                    pause_in_combat = True
                                elif combat_result == "quit":
                                    running = False
                                    quit_game = True
                                    pause_in_combat = True
                                if position not in monsters:
                                    score += 25
                                    if combat_xp_reward:
                                        award_run_experience(
                                            combat_xp_reward[0], "combat"
                                        )
                                if not survived or health <= 0:
                                    running = False
                            if position in treasures:
                                append_game_log(
                                    event_log, "Coffre ancien decouvert."
                                )
                                draw_graphical_maze(
                                    screen, grid, entry, exit_, position,
                                    monsters, treasures, level, health,
                                    max_health, potions, bombs, credits,
                                    score, profile["best_score"],
                                    high_contrast, event_log, discovered,
                                    int(time.monotonic() - run_started_at),
                                    armor=armor,
                                    weapon_damage=weapon_damage,
                                    armor_name=armor_name,
                                    weapon_name=weapon_name,
                                    monster_sprite_origins=(
                                        monster_sprite_origins
                                    ),
                                    dungeon_overlay=dungeon_overlay
                                )
                                chest_choice = graphical_treasure_popup(
                                    screen, clock, "COFFRE ANCIEN",
                                    ["Une serrure rouillee cede sous",
                                     "la pression. L'ouvrir ?"],
                                    ["OUVRIR", "PLUS TARD"], 1
                                )
                                if chest_choice is None:
                                    running = False
                                    quit_game = True
                                elif chest_choice == 0:
                                    AUDIO.play_event("chest_open")
                                    chest_reward = roll_chest_reward(
                                        rng, difficulty_level(run_mode, level)
                                    )
                                    treasure_credits = chest_reward.credits
                                    credits += treasure_credits
                                    old_potions = potions
                                    potions = (
                                        Inventory(potions, bombs)
                                        .add_potions(
                                            chest_reward.potions
                                        ).potions
                                    )
                                    potion_reward = potions - old_potions
                                    treasures.discard(position)
                                    score += 15
                                    award_run_experience(
                                        chest_reward.experience, "tresor"
                                    )
                                    reward_text = (
                                        f"+{potion_reward} POTION(S)"
                                        if potion_reward
                                        else "POTIONS AU MAXIMUM"
                                    )
                                    equipment_text = "Aucun equipement."
                                    if rng.random() < chest_reward.gear_chance:
                                        gear = roll_chest_item(
                                            rng,
                                            difficulty_level(run_mode, level)
                                        )
                                        current_name = (
                                            armor_name if gear.slot == "armor"
                                            else weapon_name
                                        )
                                        other_name = (
                                            weapon_name if gear.slot == "armor"
                                            else armor_name
                                        )
                                        other_set = equipment_set_for_name(
                                            other_name
                                        )
                                        bag_capacity = Inventory(
                                            backpack_items=tuple(
                                                backpack_items
                                            )
                                        ).backpack_capacity
                                        bag_is_full = (
                                            len(backpack_items) >= bag_capacity
                                        )
                                        old_gear = stored_equipment(
                                            gear.slot, current_name,
                                            equipment_armor
                                            if gear.slot == "armor"
                                            else weapon_damage
                                        )
                                        set_message = (
                                            "RESONANCE "
                                            f"{gear.set_key.upper()}: "
                                            "+1 degat"
                                            if gear.set_key
                                            and gear.set_key == other_set
                                            else f"Set: {gear.set_key.upper()}"
                                            if gear.set_key
                                            else "Piece sans set"
                                        )
                                        if bag_is_full:
                                            set_message += (
                                                " | Sac plein: "
                                                + (
                                                    "remplacer abandonne "
                                                    "l'ancien equipement"
                                                    if old_gear is not None
                                                    else "impossible de garder"
                                                )
                                            )
                                        equip_label = (
                                            "REMPLACER"
                                            if bag_is_full
                                            and old_gear is not None
                                            else "EQUIPER"
                                        )
                                        keep_label = (
                                            "ABANDONNER"
                                            if bag_is_full
                                            else "GARDER"
                                        )
                                        gear_choice = (
                                            graphical_treasure_popup(
                                                screen, clock,
                                                "RELIQUE TROUVEE",
                                                [
                                                    gear.display_name,
                                                    gear.effect_description,
                                                    set_message,
                                                    f"Actuel: {current_name}",
                                                ],
                                                [
                                                    equip_label, keep_label,
                                                ], 1,
                                                opened=True
                                            )
                                        )
                                        if gear_choice is None:
                                            running = False
                                            quit_game = True
                                            equipment_text = (
                                                f"Trouve: {gear.display_name}"
                                            )
                                        elif gear_choice == 0:
                                            (armor, armor_name,
                                             weapon_damage, weapon_name, _) = (
                                                equip_chest_item(
                                                    gear, armor, armor_name,
                                                    weapon_damage, weapon_name,
                                                    force=True,
                                                    armor_bonus=(
                                                        armor - equipment_armor
                                                    )
                                                )
                                            )
                                            if gear.slot == "armor":
                                                equipment_armor = (
                                                    gear.stat_value
                                                )
                                            if (old_gear is not None
                                                    and not bag_is_full):
                                                backpack_items = list(
                                                    Inventory(
                                                        backpack_items=tuple(
                                                            backpack_items
                                                        )
                                                    ).add_item(
                                                        old_gear
                                                    ).backpack_items
                                                )
                                            equipment_text = (
                                                f"Equipe: {gear.display_name}"
                                            )
                                            if old_gear is not None:
                                                equipment_text += (
                                                    "; ancien equipement "
                                                    + (
                                                        "range"
                                                        if not bag_is_full
                                                        else (
                                                            "abandonne, "
                                                            "sac plein"
                                                        )
                                                    )
                                                )
                                        else:
                                            if bag_is_full:
                                                equipment_text = (
                                                    "Sac plein: relique "
                                                    "abandonnee "
                                                    f"({gear.display_name})"
                                                )
                                            else:
                                                backpack_items = list(
                                                    Inventory(
                                                        backpack_items=tuple(
                                                            backpack_items
                                                        )
                                                    ).add_item(
                                                        gear
                                                    ).backpack_items
                                                )
                                                equipment_text = (
                                                    "Garde: "
                                                    f"{gear.display_name}"
                                                )
                                    append_game_log(
                                        event_log,
                                        f"{chest_reward.title}: "
                                        f"+{treasure_credits}$, "
                                        f"{reward_text.lower()}, "
                                        f"{equipment_text.lower()}"
                                    )
                                    draw_graphical_maze(
                                        screen, grid, entry, exit_, position,
                                        monsters, treasures, level, health,
                                        max_health, potions, bombs, credits,
                                        score, profile["best_score"],
                                        high_contrast, event_log, discovered,
                                        int(time.monotonic() - run_started_at),
                                        armor=armor,
                                        weapon_damage=weapon_damage,
                                        armor_name=armor_name,
                                        weapon_name=weapon_name,
                                        monster_sprite_origins=(
                                            monster_sprite_origins
                                        ),
                                        dungeon_overlay=dungeon_overlay
                                    )
                                    reward_choice = graphical_treasure_popup(
                                        screen, clock, chest_reward.title,
                                        [f"+{treasure_credits} CREDITS",
                                         reward_text, equipment_text],
                                        ["CONTINUER"], 0, opened=True
                                    )
                                    if reward_choice is None:
                                        running = False
                                        quit_game = True
                            update_profile(profile, score, level)

            if (should_autosave_checkpoint(settings, checkpoint_dirty)
                    and running and not pause_in_combat):
                save_current_run()
            if not running or quit_game:
                if return_to_menu and not pause_in_combat:
                    save_current_run()
                continue
            boss_challenged = False
            if position != exit_:
                boss_prompt_skipped = False
            if running and position == exit_ and not boss_prompt_skipped:
                boss_choice = draw_action_menu(
                    screen, clock, "LE GARDIEN VOUS ATTEND",
                    "Le combat est irreversible. Explorer encore ou "
                    "affronter le boss ?",
                    [
                        ("AFFRONTER LE BOSS", "fight"),
                        ("POURSUIVRE L'EXPLORATION", "explore"),
                    ],
                    escape_action="explore",
                )
                if boss_choice == "fight":
                    boss_challenged = True
                elif boss_choice == "quit":
                    running = False
                    quit_game = True
                else:
                    boss_prompt_skipped = True

            if running and position == exit_ and boss_challenged:
                GAME_UI.minimap_expanded = False
                append_game_log(event_log, f"Boss etage {level} engage.")
                encounter_floor = difficulty_level(run_mode, level)
                boss = boss_for_biome(
                    dungeon_overlay.biome.key, encounter_floor
                )
                boss_max_health = boss_health_for_floor(
                    boss, encounter_floor
                )
                boss_health = boss_max_health
                energy = BATTLE_MAX_ENERGY
                last_boss_action: Optional[int] = None
                boss_turn = 0
                last_boss_phase: Optional[str] = None
                boss_effects: dict[str, StatusEffect] = {}
                boss_debuffs: dict[str, StatusEffect] = {}
                boss_defending = False
                boss_player_damage_popup = ""
                boss_enemy_damage_popup = ""
                boss_run_effects = build_effects(
                    upgrade_ranks, unlocked_synergy_keys
                )
                boss_critical_bonus = min(
                    1.0, boss_run_effects.get("critical_chance", 0.0)
                )
                boss_critical_multiplier = (
                    1.5 + boss_run_effects.get("critical_damage", 0.0)
                )
                boss_skill_discount = int(
                    boss_run_effects.get("energy_discount", 0.0)
                )
                boss_skill_refund = int(
                    boss_run_effects.get("skill_energy_refund", 0.0)
                )
                boss_first_hit_ward_charges = max(
                    0, int(boss_run_effects.get("first_hit_ward", 0.0))
                )
                player_affinity = get_character_class(
                    character_class_id
                ).affinity
                boss_skill = available_combat_skill(
                    character_class_id, character_level, skill_ranks
                )
                boss_armor_effect, boss_armor_power = (
                    equipment_effect_for_name(armor_name)
                )
                boss_weapon_effect, boss_weapon_power = (
                    equipment_effect_for_name(weapon_name)
                )
                boss_armor_set = equipment_set_for_name(armor_name)
                boss_weapon_set = equipment_set_for_name(weapon_name)
                boss_resonance = bool(
                    boss_armor_set
                    and boss_armor_set == boss_weapon_set
                )
                if boss_resonance:
                    append_game_log(
                        event_log,
                        f"Resonance {boss_armor_set.upper()}: +1 degat."
                    )
                boss_status_tick_pending = False
                while boss_health > 0 and health > 0 and running:
                    if boss_turn and boss_debuffs:
                        boss_health, boss_debuffs, effect_events = (
                            tick_status_effects(boss_debuffs, boss_health)
                        )
                        for effect_event in effect_events:
                            append_game_log(
                                event_log, f"Boss - {effect_event}"
                            )
                        if boss_health <= 0:
                            break
                    if boss_status_tick_pending:
                        health, boss_effects, effect_events = (
                            tick_status_effects(boss_effects, health)
                        )
                        for effect_event in effect_events:
                            append_game_log(event_log, effect_event)
                        boss_status_tick_pending = False
                        if health <= 0:
                            break
                    regen_every = regeneration_interval(
                        boss_armor_effect, boss_armor_power
                    )
                    if (regen_every and boss_turn
                            and boss_turn % regen_every == 0):
                        previous_health = health
                        health = min(max_health, health + 1)
                        if health > previous_health:
                            append_game_log(
                                event_log, "Regeneration: +1 PV."
                            )
                    boss_phase = boss_phase_for_health(
                        boss, boss_health, boss_max_health
                    )
                    if boss_phase.key != last_boss_phase:
                        append_game_log(
                            event_log, f"{boss.name}: {boss_phase.name}."
                        )
                        last_boss_phase = boss_phase.key
                    boss_intent = apply_boss_phase(
                        enemy_intent_for_turn(
                            boss_turn + 1, is_boss=True,
                            floor=encounter_floor,
                            affinity=boss.affinity,
                            telegraph_interval=boss.telegraph_interval,
                        ),
                        boss_phase
                    )
                    draw_graphical_maze(
                        screen, grid, entry, exit_, position, monsters,
                        treasures, level, health, max_health, potions, bombs,
                        credits, score, profile["best_score"], high_contrast,
                        event_log, discovered,
                        int(time.monotonic() - run_started_at),
                        armor=armor, weapon_damage=weapon_damage,
                        armor_name=armor_name, weapon_name=weapon_name,
                        monster_sprite_origins=monster_sprite_origins
                    )
                    boss_skill_cost = (
                        max(1, boss_skill.energy_cost - boss_skill_discount)
                        if boss_skill is not None else 0
                    )
                    disabled_boss_commands = (
                        ({2} if potions <= 0 and bombs <= 0 else set())
                        | ({3} if (boss_skill is None
                                   or energy < boss_skill_cost)
                           else set())
                    )
                    potion_heal_amount = 3 + int(
                        boss_run_effects.get("heal_bonus", 0.0)
                    )
                    boss_command_details = {
                        1: (
                            "Ouvre quatre techniques avec leurs couts "
                            "d'energie."
                        ),
                        2: (
                            f"Objets disponibles: {potions} potion(s), "
                            f"{bombs} bombe(s)."
                        ),
                        4: "Defi, repos energisant ou garde.",
                    }
                    if boss_skill is not None:
                        boss_skill_detail = (
                            f"{boss_skill.name}: {boss_skill.description} "
                            f"Cout {boss_skill_cost} EN."
                        )
                        if damage_multiplier(
                                boss_skill.affinity, boss.affinity) > 1:
                            boss_skill_detail += " Super efficace !"
                        boss_command_details[3] = boss_skill_detail
                    else:
                        boss_command_details[3] = (
                            "Debloquez le talent de classe requis."
                        )
                    command_buttons = GAME_UI.draw_battle_scene(
                        screen, boss.name, boss_health,
                        boss_max_health, health, max_health,
                        potions, bombs, credits,
                        ["ATTAQUE", "OBJETS", "TALENT", "TACTIQUE"],
                        disabled_boss_commands, last_boss_action, True,
                        event_log, energy=energy,
                        max_energy=BATTLE_MAX_ENERGY,
                        armor=armor, weapon_damage=weapon_damage,
                        enemy_intent=boss_intent.name,
                        armor_trait=equipment_effect_label(armor_name),
                        weapon_trait=equipment_effect_label(weapon_name),
                        command_details=boss_command_details,
                        command_subtitles={
                            1: "TECHNIQUES D'ARME",
                            2: f"{potions} POTION(S) / {bombs} BOMBE(S)",
                            3: (
                                boss_skill.name.upper()[:22]
                                if boss_skill is not None
                                else "NON DEBLOQUE"
                            ),
                            4: (
                                "DEFI / REPOS / GARDE"
                                if credits >= 2 else "REPOS / GARDE"
                            ),
                        },
                        player_affinity=player_affinity,
                        enemy_affinity=boss.affinity,
                        player_statuses=tuple(
                            effect.name for effect in boss_effects.values()
                        ),
                        enemy_statuses=tuple(
                            effect.name for effect in boss_debuffs.values()
                        ),
                        player_damage_popup=boss_player_damage_popup,
                        enemy_damage_popup=boss_enemy_damage_popup,
                    )
                    pygame.display.flip()

                    boss_events = pygame.event.get()
                    resized = False
                    for boss_event in boss_events:
                        resized = (
                            handle_window_resize(boss_event) or resized
                        )
                    if resized:
                        continue
                    action_taken = False
                    for boss_event in boss_events:
                        if boss_event.type == pygame.QUIT:
                            running = False
                            quit_game = True
                        elif boss_event.type == pygame.MOUSEBUTTONDOWN:
                            if boss_event.button != 1:
                                continue
                            clicked_action = next(
                                (index + 1
                                 for index, rect in enumerate(command_buttons)
                                 if rect.collidepoint(boss_event.pos)),
                                None
                            )
                            if (clicked_action is None
                                    or clicked_action in
                                    disabled_boss_commands):
                                continue
                            selected_key = choose_battle_command(
                                screen, clock, clicked_action, True,
                                potions, bombs, credits
                            )
                            if selected_key == "quit":
                                running = False
                                quit_game = True
                                pause_in_combat = True
                                continue
                            if selected_key is None:
                                continue
                            boss_events.append(pygame.event.Event(
                                pygame.USEREVENT,
                                battle_action=selected_key
                            ))
                        elif boss_event.type in (
                                pygame.KEYDOWN, pygame.USEREVENT):
                            if boss_event.type == pygame.USEREVENT:
                                boss_key = getattr(
                                    boss_event, "battle_action", None
                                )
                                if boss_key is None:
                                    continue
                            else:
                                if (getattr(boss_event, "repeat", False)
                                        or boss_event.key
                                        != pygame.K_ESCAPE):
                                    continue
                                boss_key = pygame.key.name(
                                    boss_event.key
                                ).lower()
                            boss_player_damage_popup = ""
                            boss_enemy_damage_popup = ""
                            if boss_key == "escape":
                                pause_started_at = time.monotonic()
                                pause_action = graphical_pause_menu(
                                    screen, clock
                                )
                                run_started_at += (
                                    time.monotonic() - pause_started_at
                                )
                                if pause_action == "menu":
                                    running = False
                                    return_to_menu = True
                                    pause_in_combat = True
                                elif pause_action == "quit":
                                    running = False
                                    quit_game = True
                                    pause_in_combat = True
                            elif boss_key == "1":
                                attack, should_quit = choose_battle_attack(
                                    screen, grid, entry, exit_, position,
                                    monsters, treasures, level, boss.name,
                                    boss_health, boss_max_health, health,
                                    max_health, potions, bombs, credits,
                                    energy, True, event_log, discovered,
                                    run_started_at, weapon_damage, armor,
                                    boss_intent.name,
                                    monster_sprite_origins=(
                                        monster_sprite_origins
                                    )
                                )
                                if should_quit:
                                    running = False
                                    quit_game = True
                                    pause_in_combat = True
                                    continue
                                if attack is None:
                                    continue
                                attack_name, energy_cost = ATTACK_MOVES[
                                    attack - 1
                                ]
                                energy -= energy_cost
                                last_boss_action = 1
                                action_taken = True
                                attack_weapon_bonus = (
                                    weapon_damage + int(boss_resonance)
                                    + run_attack_bonus(
                                        boss_run_effects,
                                        ATTACKS[attack - 1].affinity,
                                        health, max_health, is_boss=True
                                    )
                                )
                                damage_result = resolve_attack(
                                    rng, attack, boss.affinity,
                                    attack_weapon_bonus,
                                    boss_critical_bonus,
                                    boss_critical_multiplier
                                )
                                damage = damage_result.damage
                                boss_enemy_damage_popup = f"-{damage} PV"
                                play_battle_hit(damage, damage_result.critical)
                                boss_health -= damage
                                weapon_note = (
                                    f" (+{attack_weapon_bonus} arme)"
                                    if attack_weapon_bonus else ""
                                )
                                append_game_log(
                                    event_log,
                                    f"{attack_name} boss: -{damage} PV"
                                    f"{weapon_note}, "
                                    f"-{energy_cost} EN."
                                )
                                if damage_result.feedback:
                                    append_game_log(
                                        event_log, damage_result.feedback
                                    )
                                (health, energy, boss_debuffs,
                                 trait_events) = resolve_weapon_trait(
                                    boss_weapon_effect, boss_weapon_power, rng,
                                    health, max_health, energy,
                                    BATTLE_MAX_ENERGY, boss_debuffs,
                                    boss_health > 0
                                )
                                for trait_event in trait_events:
                                    append_game_log(event_log, trait_event)
                            elif boss_key in ("2", "i") and potions > 0:
                                if health >= max_health:
                                    append_game_log(
                                        event_log,
                                        "PV deja au maximum; potion conservee."
                                    )
                                    continue
                                last_boss_action = 2
                                action_taken = True
                                potions = (
                                    Inventory(potions, bombs)
                                    .consume_potion().potions
                                )
                                previous_health = health
                                healing = potion_heal_amount
                                health = min(max_health, health + healing)
                                healed = health - previous_health
                                boss_player_damage_popup = f"+{healed} PV"
                                append_game_log(
                                    event_log, f"Potion: +{healed} PV."
                                )
                                AUDIO.play_event("heal")
                            elif boss_key == "3" and credits >= 2:
                                last_boss_action = 3
                                action_taken = True
                                credits -= 2
                                damage = (
                                    5 if rng.random() < 0.65 else 1
                                ) + run_attack_bonus(
                                    boss_run_effects, "neutral",
                                    health, max_health, is_boss=True
                                )
                                boss_health -= damage
                                boss_enemy_damage_popup = f"-{damage} PV"
                                play_battle_hit(damage)
                                append_game_log(
                                    event_log, f"Defi boss: -{damage} PV."
                                )
                            elif boss_key == "4" and bombs > 0:
                                last_boss_action = 4
                                action_taken = True
                                bombs = (
                                    Inventory(potions, bombs)
                                    .consume_bomb().bombs
                                )
                                damage_result = resolve_damage(
                                    rng, 4, 4, "fire", boss.affinity,
                                    weapon_bonus=run_attack_bonus(
                                        boss_run_effects, "fire",
                                        health, max_health, is_boss=True
                                    )
                                )
                                play_battle_hit(
                                    damage_result.damage,
                                    damage_result.critical
                                )
                                boss_enemy_damage_popup = (
                                    f"-{damage_result.damage} PV"
                                )
                                boss_health -= damage_result.damage
                                append_game_log(
                                    event_log,
                                    "Bombe lancee: "
                                    f"-{damage_result.damage} PV."
                                )
                                if damage_result.feedback:
                                    append_game_log(
                                        event_log, damage_result.feedback
                                    )
                            elif boss_key == "5":
                                last_boss_action = 5
                                action_taken = True
                                energy = recover_battle_energy(
                                    energy, BATTLE_MAX_ENERGY,
                                    BATTLE_REST_RECOVERY
                                )
                                append_game_log(
                                    event_log, "Repos: +4 EN."
                                )
                            elif (boss_key == "6"
                                  and boss_skill is not None
                                  and energy >= boss_skill_cost):
                                last_boss_action = 6
                                action_taken = True
                                energy -= boss_skill_cost
                                damage_result = resolve_damage(
                                    rng, boss_skill.minimum_damage,
                                    boss_skill.maximum_damage,
                                    boss_skill.affinity, boss.affinity,
                                    weapon_bonus=(
                                        weapon_damage + int(boss_resonance)
                                        + run_attack_bonus(
                                            boss_run_effects,
                                            boss_skill.affinity,
                                            health, max_health,
                                            is_skill=True, is_boss=True
                                        )
                                    ),
                                    critical_chance=boss_critical_bonus,
                                    critical_multiplier=(
                                        boss_critical_multiplier
                                    ),
                                )
                                play_battle_hit(
                                    damage_result.damage,
                                    damage_result.critical
                                )
                                boss_enemy_damage_popup = (
                                    f"-{damage_result.damage} PV"
                                )
                                boss_health -= damage_result.damage
                                append_game_log(
                                    event_log,
                                    f"{boss_skill.name}: "
                                    f"-{damage_result.damage} PV, "
                                    f"-{boss_skill_cost} EN."
                                )
                                if damage_result.feedback:
                                    append_game_log(
                                        event_log, damage_result.feedback
                                    )
                                if (boss_skill.effect == "damage_status"
                                        and boss_health > 0
                                        and rng.random()
                                        < min(
                                            1.0, boss_skill.status_chance
                                            + boss_run_effects.get(
                                                "status_chance_bonus", 0.0
                                            )
                                        )):
                                    boss_debuffs = apply_status_effect(
                                        boss_debuffs,
                                        create_status_effect(
                                            boss_skill.status_key,
                                            boss_skill.status_turns,
                                            boss_skill.status_damage,
                                        )
                                    )
                                    AUDIO.play_event("status")
                                    append_game_log(
                                        event_log,
                                        f"Boss affecte: "
                                        f"{boss_skill.status_key} "
                                        f"({boss_skill.status_turns} tour(s))."
                                    )
                                if boss_skill.effect == "damage_guard":
                                    boss_defending = True
                                    append_game_log(
                                        event_log,
                                        "Posture du bastion: garde active."
                                    )
                                    AUDIO.play_event("guard")
                                elif boss_skill.effect == "drain":
                                    previous_health = health
                                    health = min(
                                        max_health,
                                        health + boss_skill.heal_amount
                                    )
                                    boss_player_damage_popup = (
                                        f"+{health - previous_health} PV"
                                    )
                                    append_game_log(
                                        event_log,
                                        f"Drain: +{health - previous_health} "
                                        "PV."
                                    )
                                    if health > previous_health:
                                        AUDIO.play_event("heal")
                                (health, energy, boss_debuffs,
                                 trait_events) = resolve_weapon_trait(
                                    boss_weapon_effect,
                                    boss_weapon_power, rng,
                                    health, max_health, energy,
                                    BATTLE_MAX_ENERGY, boss_debuffs,
                                    boss_health > 0
                                )
                                for trait_event in trait_events:
                                    append_game_log(event_log, trait_event)
                                energy = min(
                                    BATTLE_MAX_ENERGY,
                                    energy + boss_skill_refund
                                )
                            elif boss_key == "7":
                                last_boss_action = 7
                                action_taken = True
                                boss_defending = True
                                append_game_log(
                                    event_log,
                                    "Garde: prochain coup reduit de moitie."
                                )
                                AUDIO.play_event("guard")
                            else:
                                continue
                            if action_taken:
                                boss_turn += 1
                                if boss_health > 0:
                                    boss_debuffs, boss_blocked, (
                                        blocked_events
                                    ) = consume_action_block(boss_debuffs)
                                    for blocked_event in blocked_events:
                                        append_game_log(
                                            event_log, blocked_event
                                        )
                                    if boss_blocked:
                                        raw_damage = 0
                                        damage = 0
                                        mitigated = 0
                                        boss_enemy_damage_popup = "ETOURDI"
                                    else:
                                        enemy_damage = resolve_damage(
                                            rng,
                                            boss_intent.minimum_damage,
                                            boss_intent.maximum_damage,
                                            boss_intent.affinity,
                                            player_affinity
                                        )
                                        play_battle_hit(
                                            enemy_damage.damage,
                                            enemy_damage.critical
                                        )
                                        raw_damage = enemy_damage.damage
                                        (
                                            boss_first_hit_ward_charges,
                                            boss_warded,
                                        ) = consume_first_hit_ward(
                                            boss_first_hit_ward_charges
                                        )
                                        if boss_warded:
                                            raw_damage = 0
                                            append_game_log(
                                                event_log,
                                                "Rune: coup entierement "
                                                "absorbe."
                                            )
                                        mitigated = (
                                            0 if raw_damage == 0 else
                                            mitigate_damage(raw_damage, armor)
                                        )
                                        damage = (
                                            max(1, (mitigated + 1) // 2)
                                            if boss_defending and mitigated
                                            else mitigated
                                        )
                                        if enemy_damage.feedback:
                                            append_game_log(
                                                event_log,
                                                enemy_damage.feedback
                                            )
                                    if not boss_blocked:
                                        health -= damage
                                        boss_player_damage_popup = (
                                            f"-{damage} PV"
                                        )
                                    absorbed = raw_damage - (
                                        0 if boss_blocked else mitigated
                                    )
                                    armor_note = (
                                        f" (armure -{absorbed})"
                                        if absorbed else ""
                                    )
                                    guard_note = (
                                        " (garde)" if boss_defending else ""
                                    )
                                    append_game_log(
                                        event_log,
                                        f"Boss: -{damage} PV{armor_note}"
                                        f"{guard_note}."
                                    )
                                    if boss_defending and not boss_blocked:
                                        boss_defending = False
                                    if (not boss_blocked
                                            and boss_armor_effect == "thorns"
                                            and boss_health > 0):
                                        reflected = min(
                                            boss_armor_power, boss_health
                                        )
                                        boss_health -= reflected
                                        append_game_log(
                                            event_log,
                                            f"Epines: -{reflected} PV au boss."
                                        )
                                    if not boss_blocked:
                                        poison_chance = enemy_poison_chance(
                                            boss_intent.poison_chance,
                                            boss_armor_effect,
                                            boss_armor_power
                                        )
                                        if (not boss_warded
                                                and rng.random()
                                                < poison_chance):
                                            boss_effects = apply_status_effect(
                                                boss_effects,
                                                create_status_effect(
                                                    "poison"
                                                )
                                            )
                                            AUDIO.play_event("status")
                                            append_game_log(
                                                event_log,
                                                "Statut: empoisonne "
                                                "(2 tours)."
                                            )
                                        boss_status_tick_pending = True
                                energy = recover_battle_energy(
                                    energy, BATTLE_MAX_ENERGY,
                                    BATTLE_ENERGY_REGEN
                                )
                    if not action_taken:
                        clock.tick(60)

                if quit_game or return_to_menu:
                    continue
                if health <= 0:
                    running = False
                    continue

                if not show_boss_victory(screen, clock, boss.name, level):
                    quit_game = True
                    running = False
                score += 50 * level
                boss_credits = (
                    level + boss.credit_bonus
                    + int(boss_run_effects.get("credit_bonus", 0.0))
                    + int(boss_run_effects.get("boss_credit_bonus", 0.0))
                )
                credits += boss_credits
                append_game_log(
                    event_log,
                    f"Boss vaincu etage {level}: {boss.name}, "
                    f"+{boss_credits} credits."
                )
                AUDIO.play_event("boss_victory")
                updated_meta, shard_reward = award_boss_progress(
                    meta_profile, level, f"{run_seed}:{level}"
                )
                if save_meta_progress(updated_meta):
                    meta_profile = updated_meta
                    append_game_log(
                        event_log,
                        f"Progression permanente: +{shard_reward} fragments."
                    )
                else:
                    append_game_log(
                        event_log,
                        "Echec de sauvegarde des fragments permanents."
                    )
                award_run_experience(
                    boss_experience(level, boss.experience_bonus), "boss"
                )
                floor_limit = MODES[run_mode].floor_limit
                if floor_limit is not None and level >= floor_limit:
                    run_complete = True
                    running = False
                    if run_mode == "story":
                        append_game_log(
                            event_log,
                            "Histoire terminee: le coeur du labyrinthe est "
                            "scelle."
                        )
                        updated_meta, story_reward = (
                            award_story_completion(meta_profile)
                        )
                        if save_meta_progress(updated_meta):
                            meta_profile = updated_meta
                            append_game_log(
                                event_log,
                                "Mode cauchemar debloque: "
                                f"+{story_reward} fragments."
                            )
                        else:
                            append_game_log(
                                event_log,
                                "Echec de sauvegarde du succes histoire."
                            )
                    else:
                        append_game_log(
                            event_log, "Exploration terminee."
                        )
                else:
                    transition = advance_campaign_floor(
                        run_seed, level, width, floor_base_size, entry,
                        run_mode, health, max_health, potions, bombs,
                    )
                    level += 1
                    generated_floor = transition.floor
                    width = generated_floor.width
                    height = generated_floor.height
                    exit_ = generated_floor.exit
                    grid = generated_floor.grid
                    monsters = generated_floor.monsters
                    monster_sprite_origins = {
                        point: point for point in monsters
                    }
                    treasures = generated_floor.treasures
                    dungeon_overlay = generated_floor.overlay
                    cleared_features.clear()
                    boss_prompt_skipped = False
                    rng = transition.rng
                    position = entry
                    discovered.clear()
                    reveal_nearby(position, width, height, discovered)
                    health = transition.health
                    potions = transition.potions
                    bombs = transition.bombs
                    append_game_log(
                        event_log, f"Etage {level}: +2 PV, ressources."
                    )
                    if run_mode == "story":
                        append_game_log(
                            event_log, STORY_CHAPTERS[level - 1]
                        )
                    update_profile(profile, score, level)
                    save_current_run()
                    screen.fill(PALETTE["void"])
                    GAME_UI.draw_menu_background(screen, 0)
                    transition_panel = pygame.Rect(
                        screen.get_width() // 2 - 250,
                        screen.get_height() // 2 - 100, 500, 200
                    )
                    GAME_UI.draw_panel(screen, transition_panel, "stone")
                    draw_text(
                        screen, f"ETAGE {level}",
                        (screen.get_width() // 2 - 100,
                         screen.get_height() // 2 - 45),
                        42, THEME_ACCENTS[
                            (level - 1) % len(THEME_ACCENTS)
                        ],
                        True, True
                    )
                    draw_text(screen, dungeon_overlay.biome.name,
                              (screen.get_width() // 2 - 130,
                               screen.get_height() // 2 + 15),
                              20, PALETTE["ivory"], True, True)
                    pygame.display.flip()

            clock.tick(60)

        update_profile(profile, score, level)
        save_profile(profile)
        save_run_history(event_log)
        if health <= 0 or run_complete:
            clear_active_run(active_slot)
        elif return_to_menu or quit_game:
            save_current_run()
        if quit_game:
            break
        if return_to_menu:
            continue
        result_action = draw_action_menu(
            screen, clock,
            ("HISTOIRE TERMINEE" if run_mode == "story" and run_complete
             else "EXPLORATION TERMINEE"
             if run_mode == "exploration" and run_complete
             else "RUN TERMINE"),
            (f"Etage {level}  |  Score {score}  |  "
             f"Record {profile['best_score']}"),
            [("REJOUER", "replay"),
             ("MENU PRINCIPAL", "menu"),
             ("QUITTER", "quit")]
        )
        if result_action == "replay":
            clear_active_run(active_slot)
            pending_mode = f"{run_mode}:{active_slot}"
        elif result_action == "quit":
            quit_game = True

    pygame.key.set_repeat(0)
    pygame.quit()
