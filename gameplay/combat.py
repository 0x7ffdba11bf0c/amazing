"""Deterministic enemy intents used to telegraph upcoming attacks."""

from dataclasses import dataclass
from math import ceil
from pathlib import Path
import random

from content.registry import ContentValidationError, load_json_registry
from gameplay.affinities import damage_multiplier, get_affinity
from gameplay.status_effects import StatusEffect, apply_status_effect


BATTLE_MAX_ENERGY = 10
BATTLE_ENERGY_REGEN = 2
BATTLE_REST_RECOVERY = 4


def recover_battle_energy(
        energy: int, maximum: int, amount: int = BATTLE_ENERGY_REGEN
        ) -> int:
    """Recover battle energy without exceeding its maximum."""
    return min(maximum, energy + amount)


@dataclass(frozen=True)
class EnemyIntent:
    name: str
    minimum_damage: int
    maximum_damage: int
    poison_chance: float
    affinity: str = "neutral"


@dataclass(frozen=True)
class AttackDefinition:
    key: str
    name: str
    energy_cost: int
    minimum_damage: int
    maximum_damage: int
    critical_chance: float = 0.0
    affinity: str = "neutral"

    def roll_damage(
            self, rng: random.Random, weapon_bonus: int = 0) -> int:
        """Roll one attack, resolving its critical chance and weapon bonus."""
        if type(weapon_bonus) is not int or weapon_bonus < 0:
            raise ValueError("Weapon bonus must be a non-negative integer")
        damage = rng.randint(self.minimum_damage, self.maximum_damage)
        if rng.random() < self.critical_chance:
            damage = ceil(damage * 1.5)
        return damage + weapon_bonus


@dataclass(frozen=True)
class DamageResolution:
    damage: int
    multiplier: float
    critical: bool
    affinity: str

    @property
    def feedback(self) -> str:
        """Return the short message used by the battle log and damage popup."""
        if self.multiplier == 0:
            return "Immunise !"
        if self.critical:
            return "Coup critique !"
        if self.multiplier > 1:
            return "Super efficace !"
        if self.multiplier < 1:
            return "Peu efficace..."
        return ""


def consume_first_hit_ward(charges: int) -> tuple[int, bool]:
    """Consume one full-hit ward charge when one is available."""
    if type(charges) is not int or charges < 0:
        raise ValueError("Ward charges must be a non-negative integer")
    if charges == 0:
        return 0, False
    return charges - 1, True


def resolve_damage(
        rng: random.Random, minimum: int, maximum: int,
        attack_affinity: str, target_affinity: str,
        weapon_bonus: int = 0, critical_chance: float = 0.0,
        critical_multiplier: float = 1.5
        ) -> DamageResolution:
    """Resolve random damage, criticals, affinity and equipment centrally."""
    get_affinity(attack_affinity)
    get_affinity(target_affinity)
    if (type(minimum) is not int or type(maximum) is not int
            or minimum < 0 or maximum < minimum
            or type(weapon_bonus) is not int or weapon_bonus < 0
            or isinstance(critical_chance, bool)
            or not 0 <= critical_chance <= 1
            or isinstance(critical_multiplier, bool)
            or not 1 <= critical_multiplier <= 3):
        raise ValueError("Combat damage parameters are invalid")
    base_damage = rng.randint(minimum, maximum) + weapon_bonus
    critical = bool(critical_chance and rng.random() < critical_chance)
    if critical:
        base_damage = ceil(base_damage * critical_multiplier)
    multiplier = damage_multiplier(attack_affinity, target_affinity)
    damage = (
        0 if multiplier == 0 else
        max(1, ceil(base_damage * multiplier))
    )
    return DamageResolution(damage, multiplier, critical, attack_affinity)


def resolve_attack(
        rng: random.Random, attack: int, target_affinity: str,
        weapon_bonus: int = 0, critical_bonus: float = 0.0,
        critical_multiplier: float = 1.5) -> DamageResolution:
    """Resolve a numbered player attack against a typed target."""
    if type(attack) is not int or not 1 <= attack <= len(ATTACKS):
        raise ValueError(f"Unknown attack selection: {attack}")
    if (isinstance(critical_bonus, bool)
            or not 0 <= critical_bonus <= 1
            or isinstance(critical_multiplier, bool)
            or not 1 <= critical_multiplier <= 3):
        raise ValueError("Critical bonuses are invalid")
    definition = ATTACKS[attack - 1]
    return resolve_damage(
        rng, definition.minimum_damage, definition.maximum_damage,
        definition.affinity, target_affinity, weapon_bonus,
        min(1.0, definition.critical_chance + critical_bonus),
        critical_multiplier
    )


def resolve_weapon_trait(
        effect: str, power: int, rng: random.Random,
        health: int, max_health: int, energy: int, max_energy: int,
        enemy_effects: dict[str, StatusEffect],
        enemy_alive: bool = True
        ) -> tuple[int, int, dict[str, StatusEffect], list[str]]:
    """Apply one weapon trait after an attack.

    Return updated player resources, target effects and combat-log messages.
    """
    if effect == "none":
        return health, energy, enemy_effects, []
    if (effect not in ("venom", "siphon", "focus")
            or type(power) is not int or not 1 <= power <= 3):
        raise ValueError("Weapon trait and power are invalid")
    if (type(health) is not int or type(max_health) is not int
            or not 0 <= health <= max_health
            or type(energy) is not int or type(max_energy) is not int
            or not 0 <= energy <= max_energy):
        raise ValueError("Weapon trait resources are invalid")

    events: list[str] = []
    if effect == "venom" and enemy_alive:
        if rng.random() < 0.06 * power:
            enemy_effects = apply_status_effect(
                enemy_effects, StatusEffect("poison", "Venin", 2, 1)
            )
            events.append("Venin: poison applique pour 2 tours.")
    elif effect == "siphon" and rng.random() < 0.1 * power:
        if health < max_health:
            health += 1
            events.append("Siphon: +1 PV.")
    elif effect == "focus":
        recovered = min(power, max_energy - energy)
        energy += recovered
        if recovered:
            events.append(f"Focus: +{recovered} EN.")
    return health, energy, enemy_effects, events


ATTACK_FIELDS = (
    "key", "name", "energy_cost", "minimum_damage",
    "maximum_damage", "critical_chance",
)
ATTACK_TYPES = {
    "key": str,
    "name": str,
    "energy_cost": int,
    "minimum_damage": int,
    "maximum_damage": int,
    "critical_chance": float,
}
ATTACK_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "attacks.json",
    ATTACK_FIELDS,
    field_types=ATTACK_TYPES,
)
ATTACKS = tuple(
    AttackDefinition(
        key=str(definition["key"]),
        name=str(definition["name"]),
        energy_cost=int(definition["energy_cost"]),
        minimum_damage=int(definition["minimum_damage"]),
        maximum_damage=int(definition["maximum_damage"]),
        critical_chance=float(definition["critical_chance"]),
        affinity=str(definition.get("affinity", "neutral")),
    )
    for definition in ATTACK_DATA
)
for attack in ATTACKS:
    get_affinity(attack.affinity)
    if (attack.energy_cost < 1
            or attack.minimum_damage < 1
            or attack.maximum_damage < attack.minimum_damage
            or not 0 <= attack.critical_chance <= 1):
        raise ContentValidationError(
            f"Invalid attack definition: {attack.key}"
        )


def roll_attack_damage(
        rng: random.Random, attack: int,
        weapon_bonus: int = 0) -> int:
    """Resolve a technique without target affinities for compatibility."""
    if type(attack) is not int or not 1 <= attack <= len(ATTACKS):
        raise ValueError(f"Unknown attack selection: {attack}")
    return ATTACKS[attack - 1].roll_damage(rng, weapon_bonus)


def enemy_intent_for_turn(
        turn: int, is_boss: bool = False, floor: int = 1,
        affinity: str = "neutral", telegraph_interval: int = 3
        ) -> EnemyIntent:
    """Choose a visible attack pattern before the player acts."""
    if (type(turn) is not int or turn < 1
            or type(floor) is not int or floor < 1):
        raise ValueError("Combat turn and floor must be positive integers")
    if type(telegraph_interval) is not int or telegraph_interval < 2:
        raise ValueError("Telegraph interval must be at least two turns")
    get_affinity(affinity)
    if turn % telegraph_interval == 0:
        return EnemyIntent(
            "CHARGE TELEGRAPHIEE",
            2,
            min(4, 2 + floor // 3) if is_boss else 3,
            0.25 if is_boss else 0.15,
            affinity,
        )
    if is_boss:
        return EnemyIntent(
            "ATTAQUE DU BOSS", 1, min(3, 1 + floor // 4), 0.1,
            affinity,
        )
    return EnemyIntent("FRAPPE RAPIDE", 1, 2, 0.08, affinity)
