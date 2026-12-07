"""Small deterministic balance reports for the data-backed content."""

import argparse
from dataclasses import dataclass
import random

from dungeon.biomes import biome_for_floor
from entities.bosses import (
    apply_boss_phase,
    boss_for_biome,
    boss_health_for_floor,
    boss_phase_for_health,
)
from entities.monsters import monster_for_encounter
from gameplay.abilities import (
    COMBAT_SKILLS,
    CombatSkillDefinition,
    available_combat_skill,
)
from gameplay.classes import ALL_CLASSES, get_character_class
from gameplay.combat import (
    ATTACKS,
    BATTLE_MAX_ENERGY,
    BATTLE_REST_RECOVERY,
    consume_first_hit_ward,
    enemy_intent_for_turn,
    recover_battle_energy,
    resolve_attack,
    resolve_damage,
    resolve_weapon_trait,
)
from gameplay.loot import CHEST_DATA
from gameplay.modes import MODES, difficulty_level
from gameplay.progression import (
    MAX_CHARACTER_LEVEL,
    SKILL_TREES,
    unlock_skill,
)
from gameplay.run_builds import (
    apply_upgrade,
    build_effects,
    roll_upgrade_choices,
    run_attack_bonus,
    unlocked_synergies,
)
from gameplay.stats import apply_skill_effect, mitigate_damage
from gameplay.status_effects import (
    StatusEffect,
    apply_status_effect,
    create_status_effect,
    consume_action_block,
    tick_status_effects,
)
from inventory.equipment import (
    enemy_poison_chance,
    regeneration_interval,
)
from inventory.inventory import Inventory
from inventory.items import (
    equipment_effect_for_name,
    equipment_set_for_name,
    roll_equipment,
)


STRATEGIES = (("quick", 1), ("heavy", 2))
MAX_SIMULATED_TURNS = 200


@dataclass(frozen=True)
class EncounterOutcome:
    victory: bool
    turns: int
    damage_taken: int


@dataclass(frozen=True)
class BalanceScenario:
    mode: str
    character_class: str
    floor: int
    strategy: str
    seed_count: int
    win_rate: float
    average_turns_to_kill: float | None
    average_damage_taken: float


@dataclass(frozen=True)
class BossBalanceScenario:
    mode: str
    character_class: str
    floor: int
    strategy: str
    seed_count: int
    win_rate: float
    average_turns_to_kill: float | None
    average_damage_taken: float


@dataclass(frozen=True)
class SimulationLoadout:
    character_level: int
    max_health: int
    armor: int
    weapon_damage: int
    potions: int
    bombs: int
    active_skill: CombatSkillDefinition | None
    run_effects: dict[str, float]
    armor_name: str
    weapon_name: str


def prepare_simulation_loadout(
        character_class: str, floor: int, seed: int,
        strategy: str) -> SimulationLoadout:
    """Approximate an optimistic floor-ready build from progression/loot."""
    hero = get_character_class(character_class)
    if type(floor) is not int or floor < 1:
        raise ValueError("Floor must be a positive integer")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    if strategy not in dict(STRATEGIES):
        raise ValueError(f"Unknown combat strategy: {strategy}")

    character_level = min(MAX_CHARACTER_LEVEL, max(3, floor + 2))
    skill_ranks: dict[str, int] = {}
    skill_points = character_level - 1
    stats = {
        "health": hero.max_health,
        "max_health": hero.max_health,
        "armor": hero.armor,
        "weapon_damage": hero.weapon_damage,
        "potions": hero.potions,
        "bombs": hero.bombs,
    }
    active_definition = COMBAT_SKILLS.get(character_class)
    if (active_definition is not None
            and character_level >= active_definition.required_level):
        skills = {
            skill.key: skill for skill in SKILL_TREES[character_class]
        }
        unlock_chain = [active_definition.unlock_skill]
        prerequisite = skills[active_definition.unlock_skill].prerequisite
        while prerequisite is not None:
            unlock_chain.append(prerequisite)
            prerequisite = skills[prerequisite].prerequisite
        for skill_key in reversed(unlock_chain):
            skill_ranks, skill_points, skill = unlock_skill(
                character_class, skill_ranks, character_level,
                skill_points, skill_key
            )
            stats = apply_skill_effect(stats, skill)

    progression_rng = random.Random(seed ^ (floor * 104729))
    upgrade_ranks: dict[str, int] = {}
    quick_priorities = {
        "damage_bonus": 12,
        "magic_damage_bonus": 11,
        "elemental_bonus": 10,
        "boss_damage_bonus": 9,
        "critical_chance": 8,
        "critical_damage": 7,
        "energy_discount": 6,
        "status_chance_bonus": 5,
    }
    heavy_priorities = {
        "armor": 12,
        "max_health": 11,
        "first_hit_ward": 10,
        "heal_bonus": 9,
        "damage_bonus": 8,
        "energy_discount": 7,
        "boss_damage_bonus": 6,
    }
    priorities = (
        quick_priorities if strategy == "quick" else heavy_priorities
    )
    for level in range(2, character_level + 1):
        choices = roll_upgrade_choices(
            progression_rng, level, floor, upgrade_ranks
        )
        selected = max(
            choices,
            key=lambda choice: (
                priorities.get(choice.effect, 0),
                choice.amount,
                choice.key,
            ),
        )
        upgrade_ranks = apply_upgrade(upgrade_ranks, selected.key)

    synergies = unlocked_synergies(upgrade_ranks)
    effects = build_effects(upgrade_ranks, synergies)
    stats["max_health"] += int(effects.get("max_health", 0.0))
    passive_armor_bonus = stats["armor"] - hero.armor
    passive_weapon_bonus = (
        stats["weapon_damage"] - hero.weapon_damage
    )

    armor_item = roll_equipment(progression_rng, floor, "armor")
    armor_base = hero.armor
    if armor_item.stat_value >= armor_base:
        armor_base = armor_item.stat_value
        armor_name = armor_item.display_name
    else:
        armor_name = hero.armor_name
    weapon_item = roll_equipment(progression_rng, floor, "weapon")
    weapon_base = hero.weapon_damage
    if weapon_item.stat_value >= weapon_base:
        weapon_base = weapon_item.stat_value
        weapon_name = weapon_item.display_name
    else:
        weapon_name = hero.weapon_name
    stats["armor"] = (
        armor_base + passive_armor_bonus
        + int(effects.get("armor", 0.0))
    )
    stats["weapon_damage"] = weapon_base + passive_weapon_bonus

    inventory = Inventory(stats["potions"], stats["bombs"])
    inventory = (
        inventory.add_potions(floor - 1)
        .add_bombs(floor - 1)
    )
    active_skill = available_combat_skill(
        character_class, character_level, skill_ranks
    )
    return SimulationLoadout(
        character_level=character_level,
        max_health=stats["max_health"],
        armor=stats["armor"],
        weapon_damage=stats["weapon_damage"],
        potions=inventory.potions,
        bombs=inventory.bombs,
        active_skill=active_skill,
        run_effects=effects,
        armor_name=armor_name,
        weapon_name=weapon_name,
    )


def simulate_combat_scenario(
        mode: str, character_class: str, floor: int, seed: int,
        strategy: str) -> EncounterOutcome:
    """Simulate one baseline regular encounter using the live combat rules."""
    mode_definition = MODES.get(mode)
    if mode_definition is None:
        raise ValueError(f"Unknown game mode: {mode}")
    if type(floor) is not int or floor < 1:
        raise ValueError("Floor must be a positive integer")
    if (mode_definition.floor_limit is not None
            and floor > mode_definition.floor_limit):
        raise ValueError(f"Floor {floor} is outside mode {mode}")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    attack_index = dict(STRATEGIES).get(strategy)
    if attack_index is None:
        raise ValueError(f"Unknown combat strategy: {strategy}")

    hero = get_character_class(character_class)
    encounter_floor = difficulty_level(mode, floor)
    rng = random.Random(seed)
    biome = biome_for_floor(seed, floor)
    monster = monster_for_encounter(rng, biome.key, encounter_floor)
    monster_health = monster.roll_health(rng, encounter_floor)
    hero_health = hero.max_health
    energy = BATTLE_MAX_ENERGY
    player_effects: dict[str, StatusEffect] = {}
    status_tick_pending = False
    attack = ATTACKS[attack_index - 1]
    turns = 0
    damage_taken = 0

    while (monster_health > 0 and hero_health > 0
           and turns < MAX_SIMULATED_TURNS):
        if status_tick_pending:
            previous_health = hero_health
            hero_health, player_effects, _ = tick_status_effects(
                player_effects, hero_health
            )
            damage_taken += previous_health - hero_health
            status_tick_pending = False
            if hero_health <= 0:
                break

        intent = enemy_intent_for_turn(
            turns + 1, floor=encounter_floor, affinity=monster.affinity,
            telegraph_interval=biome.enemy_telegraph_interval,
        )
        if energy < attack.energy_cost:
            energy = recover_battle_energy(
                energy, BATTLE_MAX_ENERGY, BATTLE_REST_RECOVERY
            )
        else:
            energy -= attack.energy_cost
            damage = resolve_attack(
                rng, attack_index, monster.affinity, hero.weapon_damage
            ).damage
            monster_health -= damage

        turns += 1
        if monster_health > 0:
            incoming = resolve_damage(
                rng, intent.minimum_damage, intent.maximum_damage,
                intent.affinity, hero.affinity,
            ).damage
            mitigated = (
                0 if incoming == 0
                else mitigate_damage(incoming, hero.armor)
            )
            hero_health -= mitigated
            damage_taken += mitigated
            if rng.random() < intent.poison_chance:
                player_effects = apply_status_effect(
                    player_effects, create_status_effect("poison")
                )
            status_tick_pending = True
        energy = recover_battle_energy(energy, BATTLE_MAX_ENERGY)

    return EncounterOutcome(
        victory=monster_health <= 0 and hero_health > 0,
        turns=turns,
        damage_taken=damage_taken,
    )


def simulate_boss_scenario(
        mode: str, character_class: str, floor: int, seed: int,
        strategy: str) -> EncounterOutcome:
    """Simulate a boss using live phase and enemy-intent rules."""
    mode_definition = MODES.get(mode)
    if mode_definition is None:
        raise ValueError(f"Unknown game mode: {mode}")
    if type(floor) is not int or floor < 1:
        raise ValueError("Floor must be a positive integer")
    if (mode_definition.floor_limit is not None
            and floor > mode_definition.floor_limit):
        raise ValueError(f"Floor {floor} is outside mode {mode}")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    attack_index = dict(STRATEGIES).get(strategy)
    if attack_index is None:
        raise ValueError(f"Unknown combat strategy: {strategy}")

    hero = get_character_class(character_class)
    encounter_floor = difficulty_level(mode, floor)
    rng = random.Random(seed)
    biome = biome_for_floor(seed, floor)
    boss = boss_for_biome(biome.key, encounter_floor)
    boss_max_health = boss_health_for_floor(boss, encounter_floor)
    boss_health = boss_max_health
    hero_health = hero.max_health
    energy = BATTLE_MAX_ENERGY
    boss_effects: dict[str, StatusEffect] = {}
    player_effects: dict[str, StatusEffect] = {}
    status_tick_pending = False
    attack = ATTACKS[attack_index - 1]
    turns = 0
    damage_taken = 0

    while (boss_health > 0 and hero_health > 0
           and turns < MAX_SIMULATED_TURNS):
        if turns and boss_effects:
            boss_health, boss_effects, _ = tick_status_effects(
                boss_effects, boss_health
            )
            if boss_health <= 0:
                break
        if status_tick_pending:
            previous_health = hero_health
            hero_health, player_effects, _ = tick_status_effects(
                player_effects, hero_health
            )
            damage_taken += previous_health - hero_health
            status_tick_pending = False
            if hero_health <= 0:
                break

        phase = boss_phase_for_health(
            boss, boss_health, boss_max_health
        )
        intent = apply_boss_phase(
            enemy_intent_for_turn(
                turns + 1, is_boss=True, floor=encounter_floor,
                affinity=boss.affinity,
                telegraph_interval=boss.telegraph_interval,
            ),
            phase,
        )
        if energy < attack.energy_cost:
            energy = recover_battle_energy(
                energy, BATTLE_MAX_ENERGY, BATTLE_REST_RECOVERY
            )
        else:
            energy -= attack.energy_cost
            boss_health -= resolve_attack(
                rng, attack_index, boss.affinity, hero.weapon_damage
            ).damage

        turns += 1
        if boss_health > 0:
            boss_effects, boss_blocked, _ = consume_action_block(
                boss_effects
            )
            if not boss_blocked:
                incoming = resolve_damage(
                    rng, intent.minimum_damage, intent.maximum_damage,
                    intent.affinity, hero.affinity,
                ).damage
                mitigated = (
                    0 if incoming == 0
                    else mitigate_damage(incoming, hero.armor)
                )
                hero_health -= mitigated
                damage_taken += mitigated
                if rng.random() < intent.poison_chance:
                    player_effects = apply_status_effect(
                        player_effects, create_status_effect("poison")
                    )
                status_tick_pending = True
        energy = recover_battle_energy(energy, BATTLE_MAX_ENERGY)

    return EncounterOutcome(
        victory=boss_health <= 0 and hero_health > 0,
        turns=turns,
        damage_taken=damage_taken,
    )


def simulate_prepared_combat_scenario(
        mode: str, character_class: str, floor: int, seed: int,
        strategy: str, is_boss: bool = False) -> EncounterOutcome:
    """Simulate an optimistic isolated encounter with a prepared build."""
    mode_definition = MODES.get(mode)
    if mode_definition is None:
        raise ValueError(f"Unknown game mode: {mode}")
    if type(floor) is not int or floor < 1:
        raise ValueError("Floor must be a positive integer")
    if (mode_definition.floor_limit is not None
            and floor > mode_definition.floor_limit):
        raise ValueError(f"Floor {floor} is outside mode {mode}")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    if strategy not in dict(STRATEGIES):
        raise ValueError(f"Unknown combat strategy: {strategy}")
    if type(is_boss) is not bool:
        raise ValueError("Boss selection must be a boolean")

    hero = get_character_class(character_class)
    build = prepare_simulation_loadout(
        character_class, floor, seed, strategy
    )
    encounter_floor = difficulty_level(mode, floor)
    rng = random.Random(seed)
    biome = biome_for_floor(seed, floor)
    boss = None
    if is_boss:
        boss = boss_for_biome(biome.key, encounter_floor)
        enemy_affinity = boss.affinity
        enemy_max_health = boss_health_for_floor(boss, encounter_floor)
    else:
        monster = monster_for_encounter(rng, biome.key, encounter_floor)
        enemy_affinity = monster.affinity
        enemy_max_health = monster.roll_health(rng, encounter_floor)
    enemy_health = enemy_max_health
    hero_health = build.max_health
    energy = BATTLE_MAX_ENERGY
    enemy_effects: dict[str, StatusEffect] = {}
    player_effects: dict[str, StatusEffect] = {}
    status_tick_pending = False
    defending = False
    ward_charges = max(
        0, int(build.run_effects.get("first_hit_ward", 0.0))
    )
    armor_effect, armor_power = equipment_effect_for_name(
        build.armor_name
    )
    weapon_effect, weapon_power = equipment_effect_for_name(
        build.weapon_name
    )
    resonance = (
        bool(equipment_set_for_name(build.armor_name))
        and equipment_set_for_name(build.armor_name)
        == equipment_set_for_name(build.weapon_name)
    )
    weapon_bonus = build.weapon_damage + int(resonance)
    skill_energy_discount = int(
        build.run_effects.get("energy_discount", 0.0)
    )
    skill_energy_refund = int(
        build.run_effects.get("skill_energy_refund", 0.0)
    )
    critical_bonus = min(
        1.0, build.run_effects.get("critical_chance", 0.0)
    )
    critical_multiplier = (
        1.5 + build.run_effects.get("critical_damage", 0.0)
    )
    healing = 3 + int(build.run_effects.get("heal_bonus", 0.0))
    potions = build.potions
    bombs = build.bombs
    turns = 0
    damage_taken = 0
    attack_index = dict(STRATEGIES)[strategy]
    attack = ATTACKS[attack_index - 1]
    regen_turns = regeneration_interval(armor_effect, armor_power)

    while (enemy_health > 0 and hero_health > 0
           and turns < MAX_SIMULATED_TURNS):
        if turns and enemy_effects:
            enemy_health, enemy_effects, _ = tick_status_effects(
                enemy_effects, enemy_health
            )
            if enemy_health <= 0:
                break
        if status_tick_pending:
            previous_health = hero_health
            hero_health, player_effects, _ = tick_status_effects(
                player_effects, hero_health
            )
            damage_taken += previous_health - hero_health
            status_tick_pending = False
            if hero_health <= 0:
                break

        phase = (
            boss_phase_for_health(boss, enemy_health, enemy_max_health)
            if boss is not None else None
        )
        intent = enemy_intent_for_turn(
            turns + 1,
            is_boss=boss is not None,
            floor=encounter_floor,
            affinity=enemy_affinity,
            telegraph_interval=(
                boss.telegraph_interval
                if boss is not None
                else biome.enemy_telegraph_interval
            ),
        )
        if phase is not None:
            intent = apply_boss_phase(intent, phase)

        acted = False
        if (potions > 0
                and hero_health * 2 <= build.max_health
                and hero_health < build.max_health):
            potions -= 1
            hero_health = min(build.max_health, hero_health + healing)
            acted = True
        elif bombs > 0 and turns == 0:
            bomb = resolve_damage(
                rng, 4, 4, "fire", enemy_affinity,
                weapon_bonus=weapon_bonus + run_attack_bonus(
                    build.run_effects, "fire", hero_health,
                    build.max_health, is_boss=boss is not None
                ),
                critical_chance=critical_bonus,
                critical_multiplier=critical_multiplier,
            )
            enemy_health -= bomb.damage
            bombs -= 1
            acted = True
        else:
            active_skill = build.active_skill
            skill_cost = (
                max(1, active_skill.energy_cost - skill_energy_discount)
                if active_skill is not None else 0
            )
            skill_damage = (
                (active_skill.minimum_damage + active_skill.maximum_damage)
                / 2 + weapon_bonus
                if active_skill is not None else 0.0
            )
            attack_damage = (
                (attack.minimum_damage + attack.maximum_damage)
                / 2 + weapon_bonus
            )
            use_skill = (
                active_skill is not None
                and energy >= skill_cost
                and (
                    strategy == "quick"
                    or skill_damage / skill_cost
                    >= attack_damage / attack.energy_cost
                )
            )
            if use_skill and active_skill is not None:
                energy -= skill_cost
                bonus = run_attack_bonus(
                    build.run_effects, active_skill.affinity,
                    hero_health, build.max_health, is_skill=True,
                    is_boss=boss is not None,
                )
                skill_hit = resolve_damage(
                    rng, active_skill.minimum_damage,
                    active_skill.maximum_damage, active_skill.affinity,
                    enemy_affinity, weapon_bonus=weapon_bonus + bonus,
                    critical_chance=critical_bonus,
                    critical_multiplier=critical_multiplier,
                )
                enemy_health -= skill_hit.damage
                if (active_skill.effect == "damage_status"
                        and enemy_health > 0
                        and rng.random() < min(
                            1.0, active_skill.status_chance
                            + build.run_effects.get(
                                "status_chance_bonus", 0.0
                            )
                        )):
                    enemy_effects = apply_status_effect(
                        enemy_effects,
                        create_status_effect(
                            active_skill.status_key,
                            active_skill.status_turns,
                            active_skill.status_damage,
                        ),
                    )
                if active_skill.effect == "damage_guard":
                    defending = True
                elif active_skill.effect == "drain":
                    hero_health = min(
                        build.max_health,
                        hero_health + active_skill.heal_amount,
                    )
                energy = min(
                    BATTLE_MAX_ENERGY, energy + skill_energy_refund
                )
                acted = True
            elif energy >= attack.energy_cost:
                energy -= attack.energy_cost
                hit = resolve_attack(
                    rng, attack_index, enemy_affinity,
                    weapon_bonus=weapon_bonus + run_attack_bonus(
                        build.run_effects, attack.affinity, hero_health,
                        build.max_health, is_boss=boss is not None
                    ),
                    critical_bonus=critical_bonus,
                    critical_multiplier=critical_multiplier,
                )
                enemy_health -= hit.damage
                acted = True
            else:
                energy = recover_battle_energy(
                    energy, BATTLE_MAX_ENERGY, BATTLE_REST_RECOVERY
                )
                acted = True

            if acted:
                (
                    hero_health, energy, enemy_effects, _,
                ) = resolve_weapon_trait(
                    weapon_effect, weapon_power, rng,
                    hero_health, build.max_health, energy,
                    BATTLE_MAX_ENERGY, enemy_effects, enemy_health > 0,
                )

        turns += 1
        if enemy_health > 0:
            enemy_effects, enemy_blocked, _ = consume_action_block(
                enemy_effects
            )
            if not enemy_blocked:
                ward_charges, warded = consume_first_hit_ward(
                    ward_charges
                )
                if not warded:
                    incoming = resolve_damage(
                        rng, intent.minimum_damage, intent.maximum_damage,
                        intent.affinity, hero.affinity,
                    ).damage
                    mitigated = (
                        0 if incoming == 0
                        else mitigate_damage(incoming, build.armor)
                    )
                    damage = (
                        max(1, (mitigated + 1) // 2)
                        if defending and mitigated else mitigated
                    )
                    hero_health -= damage
                    damage_taken += damage
                    if armor_effect == "thorns" and enemy_health > 0:
                        enemy_health -= min(armor_power, enemy_health)
                    poison_chance = enemy_poison_chance(
                        intent.poison_chance, armor_effect, armor_power
                    )
                    if rng.random() < poison_chance:
                        player_effects = apply_status_effect(
                            player_effects,
                            create_status_effect("poison"),
                        )
                    status_tick_pending = True
            defending = False
        energy = recover_battle_energy(energy, BATTLE_MAX_ENERGY)
        if (regen_turns and turns % regen_turns == 0
                and hero_health > 0):
            hero_health = min(build.max_health, hero_health + 1)

    return EncounterOutcome(
        victory=enemy_health <= 0 and hero_health > 0,
        turns=turns,
        damage_taken=damage_taken,
    )


def simulate_balance_scenarios(
        seed_count: int = 20, max_floor: int = 5
        ) -> tuple[BalanceScenario, ...]:
    """Compare baseline class/mode/floor/strategy outcomes across seeds."""
    if type(seed_count) is not int or seed_count < 1:
        raise ValueError("Seed count must be a positive integer")
    if type(max_floor) is not int or max_floor < 1:
        raise ValueError("Maximum floor must be a positive integer")

    results: list[BalanceScenario] = []
    for mode, definition in MODES.items():
        final_floor = min(
            max_floor,
            definition.floor_limit or max_floor,
        )
        for floor in range(1, final_floor + 1):
            for hero in ALL_CLASSES:
                for strategy, _ in STRATEGIES:
                    outcomes = [
                        simulate_combat_scenario(
                            mode, hero.key, floor, seed, strategy
                        )
                        for seed in range(seed_count)
                    ]
                    victories = [
                        outcome for outcome in outcomes
                        if outcome.victory
                    ]
                    results.append(BalanceScenario(
                        mode=mode,
                        character_class=hero.key,
                        floor=floor,
                        strategy=strategy,
                        seed_count=seed_count,
                        win_rate=(
                            sum(outcome.victory for outcome in outcomes)
                            / seed_count
                        ),
                        average_turns_to_kill=(
                            sum(outcome.turns for outcome in victories)
                            / len(victories)
                            if victories else None
                        ),
                        average_damage_taken=(
                            sum(outcome.damage_taken for outcome in outcomes)
                            / seed_count
                        ),
                    ))
    return tuple(results)


def simulate_boss_balance_scenarios(
        seed_count: int = 20, max_floor: int = 5
        ) -> tuple[BossBalanceScenario, ...]:
    """Compare baseline boss encounters across modes, floors and classes."""
    if type(seed_count) is not int or seed_count < 1:
        raise ValueError("Seed count must be a positive integer")
    if type(max_floor) is not int or max_floor < 1:
        raise ValueError("Maximum floor must be a positive integer")

    results: list[BossBalanceScenario] = []
    for mode, definition in MODES.items():
        final_floor = min(
            max_floor,
            definition.floor_limit or max_floor,
        )
        for floor in range(1, final_floor + 1):
            for hero in ALL_CLASSES:
                for strategy, _ in STRATEGIES:
                    outcomes = [
                        simulate_boss_scenario(
                            mode, hero.key, floor, seed, strategy
                        )
                        for seed in range(seed_count)
                    ]
                    victories = [
                        outcome for outcome in outcomes
                        if outcome.victory
                    ]
                    results.append(BossBalanceScenario(
                        mode=mode,
                        character_class=hero.key,
                        floor=floor,
                        strategy=strategy,
                        seed_count=seed_count,
                        win_rate=(
                            sum(outcome.victory for outcome in outcomes)
                            / seed_count
                        ),
                        average_turns_to_kill=(
                            sum(outcome.turns for outcome in victories)
                            / len(victories)
                            if victories else None
                        ),
                        average_damage_taken=(
                            sum(outcome.damage_taken for outcome in outcomes)
                            / seed_count
                        ),
                    ))
    return tuple(results)


def attack_average(attack_index: int, weapon_bonus: int = 0,
                   samples: int = 10000) -> float:
    if not 1 <= attack_index <= len(ATTACKS):
        raise ValueError("Unknown attack index")
    if type(weapon_bonus) is not int or weapon_bonus < 0:
        raise ValueError("Weapon bonus must be non-negative")
    if type(samples) is not int or samples < 1:
        raise ValueError("Sample count must be positive")
    attack = ATTACKS[attack_index - 1]
    rng = random.Random(1000 + attack_index)
    total = sum(
        attack.roll_damage(rng, weapon_bonus)
        for _ in range(samples)
    )
    return total / samples


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--max-floor", type=int, default=5)
    parser.add_argument(
        "--prepared", action="store_true",
        help="also report optimistic isolated encounters with prepared builds",
    )
    arguments = parser.parse_args(argv)
    print("A-Maze-ing balance report")
    for index, attack in enumerate(ATTACKS, start=1):
        average = attack_average(index)
        print(
            f"  {attack.name}: {attack.energy_cost} EN, "
            f"{attack.minimum_damage}-{attack.maximum_damage} damage, "
            f"average {average:.2f}"
        )
    print("  Chest profiles:")
    for profile in CHEST_DATA:
        print(
            f"  {profile['key']}: threshold {profile['threshold']:.2f}, "
            f"credits {profile['credits_min']}-{profile['credits_max']}, "
            f"gear chance {profile['gear_chance']:.2f}"
        )
    print(
        "Baseline regular encounters "
        f"({arguments.seeds} seeds, up to floor {arguments.max_floor}):"
    )
    print(
        "  mode | class | floor | strategy | win | mean TTK | "
        "mean damage taken"
    )
    for result in simulate_balance_scenarios(
            arguments.seeds, arguments.max_floor):
        mean_ttk = (
            f"{result.average_turns_to_kill:.2f}"
            if result.average_turns_to_kill is not None else "n/a"
        )
        print(
            f"  {result.mode} | {result.character_class} | "
            f"{result.floor} | {result.strategy} | "
            f"{result.win_rate:.0%} | {mean_ttk} | "
            f"{result.average_damage_taken:.2f}"
        )
    print("Baseline boss encounters:")
    print(
        "  mode | class | floor | strategy | win | mean TTK | "
        "mean damage taken"
    )
    for boss_result in simulate_boss_balance_scenarios(
            arguments.seeds, arguments.max_floor):
        mean_ttk = (
            f"{boss_result.average_turns_to_kill:.2f}"
            if boss_result.average_turns_to_kill is not None else "n/a"
        )
        print(
            f"  {boss_result.mode} | {boss_result.character_class} | "
            f"{boss_result.floor} | {boss_result.strategy} | "
            f"{boss_result.win_rate:.0%} | {mean_ttk} | "
            f"{boss_result.average_damage_taken:.2f}"
        )
    if arguments.prepared:
        for is_boss, encounter_label in (
                (False, "regular"), (True, "boss")):
            print(f"Prepared {encounter_label} encounters:")
            print(
                "  mode | class | floor | strategy | win | mean TTK | "
                "mean damage taken"
            )
            for mode, definition in MODES.items():
                final_floor = min(
                    arguments.max_floor,
                    definition.floor_limit or arguments.max_floor,
                )
                for floor in range(1, final_floor + 1):
                    for hero in ALL_CLASSES:
                        for strategy, _ in STRATEGIES:
                            outcomes = [
                                simulate_prepared_combat_scenario(
                                    mode, hero.key, floor, seed, strategy,
                                    is_boss,
                                )
                                for seed in range(arguments.seeds)
                            ]
                            victories = [
                                outcome for outcome in outcomes
                                if outcome.victory
                            ]
                            mean_ttk = "n/a"
                            if victories:
                                mean_ttk_value = (
                                    sum(outcome.turns for outcome in victories)
                                    / len(victories)
                                )
                                mean_ttk = f"{mean_ttk_value:.2f}"
                            mean_damage = (
                                sum(
                                    outcome.damage_taken
                                    for outcome in outcomes
                                ) / arguments.seeds
                            )
                            win_rate = (
                                sum(
                                    outcome.victory for outcome in outcomes
                                ) / arguments.seeds
                            )
                            print(
                                f"  {mode} | {hero.key} | {floor} | "
                                f"{strategy} | {win_rate:.0%} | "
                                f"{mean_ttk} | {mean_damage:.2f}"
                            )
    print(
        "  Baselines omit active skills, consumables, equipment drops and "
        "run upgrades; mode population and full campaigns are not simulated."
    )
    if arguments.prepared:
        print(
            "  Prepared runs are optimistic isolated encounters: each "
            "starts with an estimated upgraded build and floor supplies. "
            "They do not simulate traversal, resource depletion or a campaign."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
