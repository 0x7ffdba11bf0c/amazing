"""Historical command-line entry point and compatibility facade."""

import argparse
import random
import sys

from audio import (  # noqa: F401
    normalize_audio_settings,
)
from core.settings import (  # noqa: F401
    DEFAULT_APP_SETTINGS,
    app_settings_payload,
    normalize_app_settings,
)
from core.game_state import RunState  # noqa: F401
from dungeon.biomes import biome_for_floor, derive_subseed  # noqa: F401
from dungeon.events import (  # noqa: F401
    EventReward,
    apply_event_effects,
    dungeon_feature_id,
    event_accept_label,
    random_dungeon_event,
    resolve_event_penalty,
    resolve_event_reward,
)
from dungeon.rooms import resolve_room_outcome  # noqa: F401
from dungeon.generator import DungeonOverlay  # noqa: F401
from entities.bosses import (  # noqa: F401
    apply_boss_phase,
    boss_health_for_floor,
    boss_for_biome,
    boss_phase_for_health,
)
from entities.monsters import MONSTERS, monster_for_encounter  # noqa: F401
from game_ui import GothicUI as GothicUI, PALETTE, THEME_ACCENTS  # noqa: F401
from ui.themes import OVERLAYS, UI_TOKENS  # noqa: F401
from inventory.equipment import (  # noqa: F401
    EquipmentLoadout,
    enemy_poison_chance,
    equip_item,
    reflected_damage,
    regeneration_interval,
)
from inventory.inventory import Inventory  # noqa: F401
from inventory.items import (  # noqa: F401
    EquipmentItem,
    equipment_effect_label,
    equipment_effect_for_name,
    equipment_set_for_name,
    roll_equipment,
)
from inventory.rarity import COMMON, RARITIES  # noqa: F401
from gameplay.loot import (  # noqa: F401
    MERCHANT_TITLES,
    roll_chest_reward,
    roll_merchant_type,
    ShopOffer,
    buy_shop_offer,
    roll_shop_offers,
    shop_refresh_cost,
    shop_offer_status,
)  # noqa: F401
from gameplay.modes import (  # noqa: F401
    MODES,
    STORY_CHAPTERS,
    daily_seed,
    difficulty_level,
)
from gameplay.campaign import (  # noqa: F401
    advance_campaign_floor,
    create_floor_overlay_avoiding_entities,
    generate_campaign_floor,
)
from progression.meta_progression import (  # noqa: F401
    ACHIEVEMENTS,
    CLASS_UNLOCKS,
    META_DEFAULTS,
    MODE_UNLOCKS,
    UPGRADES as META_UPGRADES,
    award_boss_progress,
    purchase_upgrade,
    purchase_class_unlock,
    award_story_completion,
    record_monster_discovery,
    starting_bonuses,
    validate_meta_progress,
)
from maze_generator import MazeGenerator, Grid, Cell  # noqa: F401
from gameplay.classes import (  # noqa: F401
    DEFAULT_CLASS_ID,
    get_character_class,
    PLAYABLE_CLASSES,
    UNLOCKABLE_CLASSES,
)  # noqa: F401
from gameplay.abilities import available_combat_skill  # noqa: F401
from gameplay.affinities import damage_multiplier  # noqa: F401
from gameplay.combat import (  # noqa: F401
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
from gameplay.progression import (  # noqa: F401
    MAX_CHARACTER_LEVEL,
    SKILL_TREES,
    award_experience,
    boss_experience,
    enemy_experience,
    experience_to_next_level,
    PROGRESSION_CONFIG,
    available_skills,
    unlock_skill,
)
from gameplay.run_builds import (  # noqa: F401
    SYNERGIES,
    UPGRADES,
    apply_upgrade,
    build_effects,
    roll_upgrade_choices,
    run_attack_bonus,
    UpgradeDefinition,
    synergy_hint,
    unlocked_synergies as activate_synergies,
)
from gameplay.status_effects import (  # noqa: F401
    StatusEffect,
    apply_status_effect,
    consume_action_block,
    create_status_effect,
    tick_status_effects,
)
from gameplay.stats import (  # noqa: F401
    apply_character_level_up,
    apply_skill_effect,
    mitigate_damage,
)
from save_manager import (  # noqa: F401
    SAVE_SLOT_COUNT,
    SaveStoreError,
    clear_save,
    has_save,
    load_history_record,
    load_meta_progress_record,
    load_profile_record,
    load_save,
    load_preferences,
    restore_run_payload,
    save_path_for_slot,
    write_history_record,
    write_meta_progress_record,
    write_profile_record,
    write_preferences,
    write_save,
)
from ui.generator import (  # noqa: F401
    draw_generator_preview,
    format_room_markers,
    generator_layout,
)
from ui.sprite_assets import (  # noqa: F401
    ALTAR,
    BOMB,
    CHEST_CLOSED,
    CHEST_IRON,
    COIN,
    DARK_DAGGER,
    DARK_GREATSWORD,
    DARK_RUNIC_SIGIL,
    DARK_SPEAR,
    KEY,
    POTION,
    STAIRS_DOWN,
    STAIRS_UP,
    SWORD,
    SpriteSpec,
    map_monster_sprite,
)

from ui.screens.terminal import (  # noqa: F401
    LEVEL_THEMES,
    LevelTheme,
    animate_path,
    can_move,
    move_position,
    paint,
    play_adventure,
    read_key,
    render,
    show_level_art,
    show_monster_art,
    show_shop,
    show_treasure_art,
    show_victory,
)


from ui.application import AUDIO, GAME_UI, pygame  # noqa: F401
from ui.screens.battle import (  # noqa: F401
    choose_battle_attack,
    choose_battle_command,
    draw_action_menu,
    draw_event_menu,
    show_boss_victory,
    wait_for_battle_input,
)
from ui.screens.common import draw_text  # noqa: F401
from ui.screens.maze import (  # noqa: F401
    draw_graphical_maze,
    reveal_event_map,
    reveal_nearby,
)

from ui.screens.menus import (  # noqa: F401
    choose_graphical_class,
    choose_graphical_skill,
    choose_graphical_upgrade,
    graphical_pause_menu,
    show_graphical_bestiary,
    show_graphical_help,
    show_graphical_page,
    show_graphical_run_status,
)  # noqa: F401
from ui.screens.popups import (  # noqa: F401
    graphical_inventory_popup,
    graphical_shop,
    graphical_shop_popup,
    graphical_treasure_popup,
)  # noqa: F401

from core.app_services import (  # noqa: F401
    META_PROFILE_PATH,
    PROFILE_PATH,
    RUN_HISTORY_PATH,
    RUN_SAVE_PATH,
    SETTINGS_PATH,
    clear_active_run,
    load_app_settings,
    load_meta_progress,
    load_profile,
    load_run_history,
    restore_active_run,
    save_active_run,
    save_app_settings,
    save_meta_progress,
    save_profile,
    save_run_history,
    should_autosave_checkpoint,
    update_profile,
)
from core.events import append_game_log  # noqa: F401
from inventory.actions import (  # noqa: F401
    _base_armor_stat,
    equip_backpack_item,
    equip_chest_gear,
    equip_chest_item,
    roll_chest_equipment,
    roll_chest_item,
    stored_equipment,
    unequip_backpack_slot,
)

from core.maze_config import (  # noqa: F401
    MazeConfig,
    create_maze,
    export_maze,
    load_config,
    path_to_directions,
    validate_maze,
)
from ui.screens.generator import graphical_maze_generator  # noqa: F401

from ui.screens.menus import (  # noqa: F401
    choose_graphical_save_slot,
    graphical_main_menu,
    show_graphical_settings,
    show_meta_progression_menu,
)  # noqa: F401

from gameplay.combat_scene import (  # noqa: F401
    play_battle_hit,
    run_graphical_combat,
)

from gameplay.run_session import play_graphical_adventure

WALL_COLORS = [47, 44, 45, 46, 43]
ATTACK_MOVES = tuple(
    (attack.name, attack.energy_cost) for attack in ATTACKS
)
ATTACK_ICONS = (
    DARK_DAGGER, DARK_GREATSWORD, DARK_RUNIC_SIGIL, DARK_SPEAR,
)


def roll_attack_damage(
        rng: random.Random, attack: int, weapon_bonus: int = 0) -> int:
    """Roll damage for one of the four distinct energy-based techniques."""
    if type(attack) is not int or not 1 <= attack <= len(ATTACKS):
        raise ValueError(f"Unknown attack selection: {attack}")
    return ATTACKS[attack - 1].roll_damage(rng, weapon_bonus)


def interactive(config: MazeConfig) -> None:
    """Run the interactive terminal menu."""
    width, height = int(config["WIDTH"]), int(config["HEIGHT"])
    pattern = MazeGenerator.pattern_cells(width, height)
    if not pattern:
        print("Warning: maze is too small for the 42 pattern.")
    seed = int(config["SEED"])
    grid, entry, exit_ = create_maze(config, seed)
    color_index = 0
    show_path = False

    while True:
        path = (MazeGenerator.shortest_path(grid, entry, exit_)
                if show_path else None)
        print("\033[2J\033[H", end="")
        print(render(grid, entry, exit_, pattern,
                     WALL_COLORS[color_index], path))
        print("\n=== A-Maze-ing ===")
        print("1. Re-generate a new maze")
        print("2. Show / Hide the shortest path")
        print("3. Rotate the wall colours")
        print("4. Animate the shortest path")
        print("5. Play the monster adventure")
        print("6. Quit")
        choice = input("Choice? (1-6): ").strip()
        if choice == "1":
            seed += 1
            grid, entry, exit_ = create_maze(config, seed)

        elif choice == "2":
            show_path = not show_path

        elif choice == "3":
            color_index = (color_index + 1) % len(WALL_COLORS)

        elif choice == "4":
            animate_path(
                grid,
                entry,
                exit_,
                pattern,
                WALL_COLORS[color_index]
            )

        elif choice == "5":
            play_graphical_adventure(grid, entry, exit_, pattern, seed)

        elif choice == "6":
            break

        else:
            input("Invalid choice. Press Enter to continue.")


def main() -> int:
    """Parse arguments and launch the application."""
    parser = argparse.ArgumentParser(
        description="Generate and display an A-Maze-ing maze."
    )
    parser.add_argument("config", help="configuration file")
    args = parser.parse_args()
    try:
        config = load_config(args.config)
        interactive(config)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nExiting.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
