"""Combat scene orchestration for graphical runs."""

from __future__ import annotations

import random
import time
from typing import Any, Callable, Optional

from dungeon.biomes import get_biome
from entities.monsters import monster_for_encounter
from inventory.equipment import (
    enemy_poison_chance,
    reflected_damage,
    regeneration_interval,
)
from inventory.inventory import Inventory
from inventory.items import (
    equipment_effect_label,
    equipment_effect_for_name,
    equipment_set_for_name,
)
from gameplay.modes import difficulty_level
from maze_generator import Grid, Cell
from gameplay.classes import DEFAULT_CLASS_ID, get_character_class
from gameplay.abilities import available_combat_skill
from gameplay.affinities import damage_multiplier
from gameplay.combat import (
    ATTACKS,
    BATTLE_ENERGY_REGEN,
    BATTLE_MAX_ENERGY,
    BATTLE_REST_RECOVERY,
    consume_first_hit_ward,
    enemy_intent_for_turn,
    recover_battle_energy,
    resolve_attack,
    resolve_damage,
    resolve_weapon_trait,
)
from gameplay.progression import enemy_experience
from gameplay.run_builds import run_attack_bonus
from gameplay.status_effects import (
    StatusEffect,
    apply_status_effect,
    consume_action_block,
    create_status_effect,
    tick_status_effects,
)
from gameplay.stats import mitigate_damage
from ui.sprite_assets import map_monster_sprite
from ui.application import AUDIO, GAME_UI, pygame
from ui.screens.battle import (
    choose_battle_attack,
    choose_battle_command,
    wait_for_battle_input,
)
from ui.screens.maze import draw_graphical_maze
from ui.screens.menus import graphical_pause_menu
from core.events import append_game_log

ATTACK_MOVES = tuple((attack.name, attack.energy_cost) for attack in ATTACKS)


def play_battle_hit(damage: int, critical: bool = False) -> None:
    """Play distinct impact feedback when an attack deals damage."""
    if damage > 0:
        AUDIO.play_event("critical_hit" if critical else "battle_hit")


def run_graphical_combat(screen: Any, grid: Grid, entry: Cell,
                         exit_: Cell, position: Cell,
                         monsters: set[Cell], treasures: set[Cell],
                         level: int, health: int, max_health: int,
                         potions: int, bombs: int, credits: int,
                         rng: random.Random, clock: Any,
                         event_log: list[str],
                         discovered: set[Cell],
                         run_started_at: float, armor: int = 0,
                         weapon_damage: int = 0,
                         biome_key: str = "catacombs",
                         run_mode: str = "endless",
                         armor_name: str = "AUCUNE",
                         weapon_name: str = "AUCUNE",
                         on_monster_discovered: Optional[
                             Callable[[str], None]] = None,
                         character_class_id: str = DEFAULT_CLASS_ID,
                         character_level: int = 1,
                         skill_ranks: Optional[dict[str, int]] = None,
                         on_monster_defeated: Optional[
                             Callable[[int], None]] = None,
                         run_effects: Optional[dict[str, float]] = None,
                         monster_sprite_origins: Optional[
                             dict[Cell, Cell]
                         ] = None
                         ) -> tuple[bool, int, int, int, int, str]:
    """Pause in Pygame and resolve one monster encounter."""
    GAME_UI.minimap_expanded = False
    encounter_floor = difficulty_level(run_mode, level)
    monster = monster_for_encounter(rng, biome_key, encounter_floor)
    player_affinity = get_character_class(character_class_id).affinity
    active_skill = available_combat_skill(
        character_class_id, character_level, skill_ranks or {}
    )
    run_effects = dict(run_effects or {})

    def player_attack_bonus(
            affinity: str, is_skill: bool = False,
            is_boss: bool = False) -> int:
        return run_attack_bonus(
            run_effects, affinity, health, max_health,
            is_skill, is_boss
        )

    critical_bonus = min(
        1.0, run_effects.get("critical_chance", 0.0)
    )
    critical_multiplier = 1.5 + run_effects.get("critical_damage", 0.0)
    skill_energy_discount = int(
        run_effects.get("energy_discount", 0.0)
    )
    skill_energy_refund = int(
        run_effects.get("skill_energy_refund", 0.0)
    )
    sprite_origin = (
        monster_sprite_origins.get(position, position)
        if monster_sprite_origins is not None else position
    )
    enemy_sprite = map_monster_sprite(
        biome_key, sprite_origin[0], sprite_origin[1]
    )
    armor_effect, armor_power = equipment_effect_for_name(armor_name)
    weapon_effect, weapon_power = equipment_effect_for_name(weapon_name)
    armor_set = equipment_set_for_name(armor_name)
    weapon_set = equipment_set_for_name(weapon_name)
    resonance = bool(armor_set and armor_set == weapon_set)
    if on_monster_discovered is not None:
        on_monster_discovered(monster.key)
    monster_max_health = monster.roll_health(rng, encounter_floor)
    monster_health = monster_max_health
    monster_effects: dict[str, StatusEffect] = {}
    append_game_log(
        event_log,
        f"Rencontre: {monster.name}"
        f"{' (rare)' if monster.rare else ''}."
    )
    if resonance:
        append_game_log(
            event_log, f"Resonance {armor_set.upper()}: +1 degat."
        )
    AUDIO.play_event("combat")
    energy = BATTLE_MAX_ENERGY
    last_action: Optional[int] = None
    turn = 0
    active_effects: dict[str, StatusEffect] = {}
    status_tick_pending = False
    defending = False
    first_hit_ward_charges = max(
        0, int(run_effects.get("first_hit_ward", 0.0))
    )
    player_damage_popup = ""
    enemy_damage_popup = ""

    while monster_health > 0 and health > 0:
        if turn and monster_effects:
            monster_health, monster_effects, effect_events = (
                tick_status_effects(monster_effects, monster_health)
            )
            for effect_event in effect_events:
                append_game_log(event_log, f"Monstre - {effect_event}")
            if monster_health <= 0:
                break
        regen_every = regeneration_interval(armor_effect, armor_power)
        if regen_every and turn and turn % regen_every == 0:
            previous_health = health
            health = min(max_health, health + 1)
            if health > previous_health:
                append_game_log(event_log, "Regeneration: +1 PV.")
        if status_tick_pending:
            health, active_effects, effect_events = tick_status_effects(
                active_effects, health
            )
            for effect_event in effect_events:
                append_game_log(event_log, effect_event)
            status_tick_pending = False
            if health <= 0:
                break
        intent = enemy_intent_for_turn(
            turn + 1, floor=encounter_floor, affinity=monster.affinity,
            telegraph_interval=get_biome(
                biome_key
            ).enemy_telegraph_interval,
        )
        draw_graphical_maze(screen, grid, entry, exit_, position,
                            monsters, treasures, level, health,
                            max_health, potions, bombs, credits,
                            event_log=event_log, discovered=discovered,
                            elapsed_seconds=int(
                                time.monotonic() - run_started_at
                            ), armor=armor, weapon_damage=weapon_damage,
                            armor_name=armor_name,
                            weapon_name=weapon_name,
                            monster_sprite_origins=monster_sprite_origins)
        skill_cost = (
            max(1, active_skill.energy_cost - skill_energy_discount)
            if active_skill is not None else 0
        )
        potion_heal_amount = 3 + int(
            run_effects.get("heal_bonus", 0.0)
        )
        disabled_commands = (
            ({2} if potions <= 0 and bombs <= 0 else set())
            | ({3} if (active_skill is None
                       or energy < skill_cost) else set())
        )
        command_details = {
            1: (
                "Ouvre quatre techniques avec leurs couts "
                "d'energie."
            ),
            2: (
                f"Objets disponibles: {potions} potion(s), {bombs} bombe(s)."
            ),
            4: "Fuite hasardeuse, repos energisant ou garde.",
        }
        if active_skill is not None:
            skill_detail = (
                f"{active_skill.name}: {active_skill.description} "
                f"Cout {skill_cost} EN."
            )
            if damage_multiplier(
                    active_skill.affinity, monster.affinity) > 1:
                skill_detail += " Super efficace !"
            command_details[3] = skill_detail
        else:
            command_details[3] = (
                "Debloquez le talent de classe requis pour cette competence."
            )
        command_buttons = GAME_UI.draw_battle_scene(
            screen, monster.name,
            monster_health, monster_max_health, health, max_health,
            potions, bombs, credits,
            ["ATTAQUE", "OBJETS", "TALENT", "TACTIQUE"],
            disabled_commands, last_action, False, event_log,
            energy=energy, max_energy=BATTLE_MAX_ENERGY,
            armor=armor, weapon_damage=weapon_damage,
            enemy_intent=intent.name,
            armor_trait=equipment_effect_label(armor_name),
            weapon_trait=equipment_effect_label(weapon_name),
            enemy_sprite=enemy_sprite,
            command_details=command_details,
            command_subtitles={
                1: "TECHNIQUES D'ARME",
                2: f"{potions} POTION(S) / {bombs} BOMBE(S)",
                3: (
                    active_skill.name.upper()[:22]
                    if active_skill is not None else "NON DEBLOQUE"
                ),
                4: "FUITE / REPOS / GARDE",
            },
            player_affinity=player_affinity,
            enemy_affinity=monster.affinity,
            player_statuses=tuple(
                effect.name for effect in active_effects.values()
            ),
            enemy_statuses=tuple(
                effect.name for effect in monster_effects.values()
            ),
            player_damage_popup=player_damage_popup,
            enemy_damage_popup=enemy_damage_popup,
        )
        pygame.display.flip()

        event = wait_for_battle_input()
        if event.type == pygame.QUIT:
            return False, health, potions, bombs, credits, "quit"
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button != 1:
                continue
            action = next(
                (index + 1 for index, rect in enumerate(command_buttons)
                 if rect.collidepoint(event.pos)),
                None
            )
            if action is None or action in disabled_commands:
                continue
            key = choose_battle_command(
                screen, clock, action, False, potions, bombs, credits
            )
            if key == "quit":
                return False, health, potions, bombs, credits, "quit"
            if key is None:
                continue
        elif event.type == pygame.KEYDOWN:
            if (getattr(event, "repeat", False)
                    or event.key != pygame.K_ESCAPE):
                continue
            key = pygame.key.name(event.key).lower()
        else:
            continue

        if key == "escape":
            pause_started_at = time.monotonic()
            pause_action = graphical_pause_menu(screen, clock)
            run_started_at += time.monotonic() - pause_started_at
            if pause_action == "resume":
                continue
            return False, health, potions, bombs, credits, pause_action
        player_damage_popup = ""
        enemy_damage_popup = ""
        if key == "1":
            attack, should_quit = choose_battle_attack(
                screen, grid, entry, exit_, position, monsters, treasures,
                level, monster.name,
                monster_health, monster_max_health, health, max_health,
                potions, bombs, credits, energy, False, event_log,
                discovered, run_started_at, weapon_damage, armor,
                intent.name, enemy_sprite, monster_sprite_origins
            )
            if should_quit:
                return False, health, potions, bombs, credits, "quit"
            if attack is None:
                continue
            attack_name, energy_cost = ATTACK_MOVES[attack - 1]
            energy -= energy_cost
            last_action = 1
            attack_affinity = ATTACKS[attack - 1].affinity
            attack_weapon_bonus = (
                weapon_damage + int(resonance)
                + player_attack_bonus(attack_affinity)
            )
            damage_result = resolve_attack(
                rng, attack, monster.affinity, attack_weapon_bonus,
                critical_bonus, critical_multiplier
            )
            damage = damage_result.damage
            enemy_damage_popup = f"-{damage} PV"
            play_battle_hit(damage, damage_result.critical)
            monster_health -= damage
            weapon_note = (
                f" (+{attack_weapon_bonus} arme)"
                if attack_weapon_bonus else ""
            )
            append_game_log(
                event_log,
                f"{attack_name}: -{damage} PV{weapon_note}, "
                f"-{energy_cost} EN."
            )
            if damage_result.feedback:
                append_game_log(event_log, damage_result.feedback)
            (health, energy, monster_effects, trait_events) = (
                resolve_weapon_trait(
                    weapon_effect, weapon_power, rng,
                    health, max_health, energy, BATTLE_MAX_ENERGY,
                    monster_effects, monster_health > 0
                )
            )
            for trait_event in trait_events:
                append_game_log(event_log, trait_event)
        elif key in ("2", "i"):
            if potions > 0:
                if health >= max_health:
                    append_game_log(
                        event_log,
                        "PV deja au maximum; potion conservee."
                    )
                    continue
                last_action = 2
                potions = Inventory(potions, bombs).consume_potion().potions
                previous_health = health
                health = min(max_health, health + potion_heal_amount)
                healed = health - previous_health
                player_damage_popup = f"+{healed} PV"
                append_game_log(event_log, f"Potion: +{healed} PV.")
                AUDIO.play_event("heal")
            else:
                continue
        elif key == "3":
            last_action = 3
            if rng.random() < 0.55:
                append_game_log(event_log, "Fuite reussie.")
                return True, health, potions, bombs, credits, "fled"
            append_game_log(event_log, "Fuite ratee.")
        elif key == "4":
            if bombs > 0:
                last_action = 4
                bombs = Inventory(potions, bombs).consume_bomb().bombs
                damage_result = resolve_damage(
                    rng, 4, 4, "fire", monster.affinity,
                    weapon_bonus=player_attack_bonus("fire")
                )
                play_battle_hit(
                    damage_result.damage, damage_result.critical
                )
                enemy_damage_popup = f"-{damage_result.damage} PV"
                monster_health -= damage_result.damage
                append_game_log(
                    event_log,
                    f"Bombe lancee: -{damage_result.damage} PV."
                )
                if damage_result.feedback:
                    append_game_log(event_log, damage_result.feedback)
            else:
                continue
        elif key == "5":
            last_action = 5
            energy = recover_battle_energy(
                energy, BATTLE_MAX_ENERGY, BATTLE_REST_RECOVERY
            )
            append_game_log(event_log, "Repos: +4 EN.")
        elif key == "6":
            skill_cost = (
                max(1, active_skill.energy_cost - skill_energy_discount)
                if active_skill is not None else 0
            )
            if active_skill is None or energy < skill_cost:
                continue
            last_action = 6
            energy -= skill_cost
            damage_result = resolve_damage(
                rng, active_skill.minimum_damage,
                active_skill.maximum_damage, active_skill.affinity,
                monster.affinity,
                weapon_bonus=(
                    weapon_damage + int(resonance)
                    + player_attack_bonus(active_skill.affinity, True)
                ),
                critical_chance=critical_bonus,
                critical_multiplier=critical_multiplier,
            )
            play_battle_hit(
                damage_result.damage, damage_result.critical
            )
            enemy_damage_popup = f"-{damage_result.damage} PV"
            monster_health -= damage_result.damage
            append_game_log(
                event_log,
                f"{active_skill.name}: -{damage_result.damage} PV, "
                f"-{skill_cost} EN."
            )
            if damage_result.feedback:
                append_game_log(event_log, damage_result.feedback)
            if (active_skill.effect == "damage_status"
                    and monster_health > 0
                    and rng.random() < min(
                        1.0, active_skill.status_chance
                        + run_effects.get("status_chance_bonus", 0.0)
                    )):
                monster_effects = apply_status_effect(
                    monster_effects,
                    create_status_effect(
                        active_skill.status_key,
                        active_skill.status_turns,
                        active_skill.status_damage,
                    )
                )
                AUDIO.play_event("status")
                append_game_log(
                    event_log,
                    f"Statut: {active_skill.status_key} "
                    f"({active_skill.status_turns} tour(s))."
                )
            if active_skill.effect == "damage_guard":
                defending = True
                append_game_log(
                    event_log, "Posture du bastion: garde active."
                )
                AUDIO.play_event("guard")
            elif active_skill.effect == "drain":
                previous_health = health
                health = min(
                    max_health, health + active_skill.heal_amount
                )
                restored = health - previous_health
                player_damage_popup = f"+{restored} PV"
                append_game_log(event_log, f"Drain: +{restored} PV.")
                if restored:
                    AUDIO.play_event("heal")
            (health, energy, monster_effects, trait_events) = (
                resolve_weapon_trait(
                    weapon_effect, weapon_power, rng,
                    health, max_health, energy, BATTLE_MAX_ENERGY,
                    monster_effects, monster_health > 0
                )
            )
            for trait_event in trait_events:
                append_game_log(event_log, trait_event)
            energy = min(
                BATTLE_MAX_ENERGY, energy + skill_energy_refund
            )
        elif key == "7":
            last_action = 7
            defending = True
            append_game_log(
                event_log, "Garde: prochain coup reduit de moitie."
            )
            AUDIO.play_event("guard")
        else:
            continue

        turn += 1
        if monster_health > 0:
            monster_effects, enemy_blocked, blocked_events = (
                consume_action_block(monster_effects)
            )
            for blocked_event in blocked_events:
                append_game_log(event_log, blocked_event)
            if enemy_blocked:
                enemy_damage_popup = "ETOURDI"
            if not enemy_blocked:
                enemy_damage = resolve_damage(
                    rng, intent.minimum_damage, intent.maximum_damage,
                    intent.affinity, player_affinity
                )
                play_battle_hit(
                    enemy_damage.damage, enemy_damage.critical
                )
                raw_damage = enemy_damage.damage
                first_hit_ward_charges, warded = consume_first_hit_ward(
                    first_hit_ward_charges
                )
                if warded:
                    raw_damage = 0
                    append_game_log(
                        event_log, "Rune: coup entierement absorbe."
                    )
                mitigated = (
                    0 if raw_damage == 0
                    else mitigate_damage(raw_damage, armor)
                )
                damage = (
                    max(1, (mitigated + 1) // 2)
                    if defending and mitigated else mitigated
                )
                health -= damage
                player_damage_popup = f"-{damage} PV"
                absorbed = raw_damage - mitigated
                armor_note = (
                    f" (armure -{absorbed})" if absorbed else ""
                )
                guard_note = " (garde)" if defending else ""
                append_game_log(
                    event_log,
                    f"Monstre: -{damage} PV{armor_note}{guard_note}."
                )
                if enemy_damage.feedback:
                    append_game_log(
                        event_log, enemy_damage.feedback
                    )
                if defending:
                    defending = False
                if armor_effect == "thorns" and monster_health > 0:
                    reflected = reflected_damage(
                        armor_effect, armor_power, monster_health
                    )
                    monster_health -= reflected
                    append_game_log(
                        event_log,
                        f"Epines: -{reflected} PV au monstre."
                    )
                poison_chance = enemy_poison_chance(
                    intent.poison_chance, armor_effect, armor_power
                )
                if not warded and rng.random() < poison_chance:
                    active_effects = apply_status_effect(
                        active_effects, create_status_effect("poison")
                    )
                    AUDIO.play_event("status")
                    append_game_log(
                        event_log, "Statut: empoisonne (2 tours)."
                    )
                status_tick_pending = True
        energy = recover_battle_energy(
            energy, BATTLE_MAX_ENERGY, BATTLE_ENERGY_REGEN
        )
    if health <= 0:
        append_game_log(event_log, "Combat perdu.")
        return False, health, potions, bombs, credits, "dead"
    reward = (
        rng.randint(3, 6) + monster.credit_bonus
        + int(run_effects.get("credit_bonus", 0.0))
    )
    credits += reward
    monsters.discard(position)
    if monster_sprite_origins is not None:
        monster_sprite_origins.pop(position, None)
    rare_note = " (rare)" if monster.rare else ""
    append_game_log(
        event_log, f"Combat gagne{rare_note}: +{reward} credits."
    )
    AUDIO.play_event("victory")
    if on_monster_defeated is not None:
        on_monster_defeated(enemy_experience(
            monster.experience, encounter_floor, monster.rare
        ))
    return True, health, potions, bombs, credits, "won"
