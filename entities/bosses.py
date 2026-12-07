"""Biome bosses with deterministic health-threshold phases."""

from dataclasses import dataclass
from pathlib import Path

from content.registry import ContentValidationError, load_json_registry

from gameplay.combat import EnemyIntent
from gameplay.affinities import affinity_for_biome, get_affinity


@dataclass(frozen=True)
class BossPhase:
    key: str
    name: str
    health_threshold: float
    damage_bonus: int
    poison_bonus: float


@dataclass(frozen=True)
class BossDefinition:
    key: str
    name: str
    biome: str
    base_health: int
    credit_bonus: int
    experience_bonus: int
    phases: tuple[BossPhase, ...]
    affinity: str = "neutral"
    telegraph_interval: int = 3


STANDARD_PHASES = (
    BossPhase("veil", "VOILE", 1.0, 0, 0.0),
    BossPhase("unbound", "DECHAINE", 0.5, 1, 0.05),
    BossPhase("despair", "DERNIER SOUFFLE", 0.25, 2, 0.1),
)

BOSS_FIELDS = (
    "key", "name", "biome", "base_health",
    "credit_bonus", "experience_bonus", "telegraph_interval", "phases",
)
BOSS_TYPES = {
    "key": str,
    "name": str,
    "biome": str,
    "base_health": int,
    "credit_bonus": int,
    "experience_bonus": int,
    "telegraph_interval": int,
    "phases": list,
}
BOSS_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "bosses.json",
    BOSS_FIELDS,
    field_types=BOSS_TYPES,
)


def load_boss_phases(raw: object, boss_key: str) -> tuple[
        BossPhase, ...]:
    """Validate and convert a boss's JSON phase definitions."""
    if not isinstance(raw, list):
        raise ContentValidationError(
            f"{boss_key}: phases must be a JSON array"
        )
    phases: list[BossPhase] = []
    phase_keys: set[str] = set()
    required = (
        "key", "name", "health_threshold",
        "damage_bonus", "poison_bonus",
    )
    for index, raw_phase in enumerate(raw):
        if not isinstance(raw_phase, dict):
            raise ContentValidationError(
                f"{boss_key}: phase {index} must be a JSON object"
            )
        missing = [field for field in required if field not in raw_phase]
        if missing:
            raise ContentValidationError(
                f"{boss_key}: phase {index} missing "
                f"{', '.join(missing)}"
            )
        key = raw_phase["key"]
        name = raw_phase["name"]
        threshold = raw_phase["health_threshold"]
        damage_bonus = raw_phase["damage_bonus"]
        poison_bonus = raw_phase["poison_bonus"]
        if (not isinstance(key, str) or not key
                or key in phase_keys
                or not isinstance(name, str) or not name):
            raise ContentValidationError(
                f"{boss_key}: phase {index} key/name is invalid"
            )
        if (isinstance(threshold, bool)
                or not isinstance(threshold, (int, float))
                or not 0 < threshold <= 1
                or type(damage_bonus) is not int or damage_bonus < 0
                or isinstance(poison_bonus, bool)
                or not isinstance(poison_bonus, (int, float))
                or not 0 <= poison_bonus <= 1):
            raise ContentValidationError(
                f"{boss_key}: phase {index} values are invalid"
            )
        phase_keys.add(key)
        phases.append(BossPhase(
            key, name, float(threshold),
            damage_bonus, float(poison_bonus),
        ))
    if not phases:
        raise ContentValidationError(
            f"{boss_key}: boss must define at least one phase"
        )
    return tuple(phases)


BOSSES = tuple(
    BossDefinition(
        key=definition["key"],
        name=definition["name"],
        biome=definition["biome"],
        base_health=definition["base_health"],
        credit_bonus=definition["credit_bonus"],
        experience_bonus=definition["experience_bonus"],
        phases=load_boss_phases(definition["phases"], definition["key"]),
        affinity=str(definition.get(
            "affinity", affinity_for_biome(str(definition["biome"]))
        )),
        telegraph_interval=definition["telegraph_interval"],
    )
    for definition in BOSS_DATA
)
for boss in BOSSES:
    get_affinity(boss.affinity)
    if (boss.base_health < 1 or boss.credit_bonus < 0
            or type(boss.telegraph_interval) is not int
            or boss.telegraph_interval < 2):
        raise ContentValidationError(
            f"Invalid boss definition: {boss.key}"
        )
BOSS_BY_BIOME = {boss.biome: boss for boss in BOSSES}
if len(BOSS_BY_BIOME) != len(BOSSES):
    raise ContentValidationError("Each biome must have exactly one boss")


def boss_for_biome(biome: str, floor: int) -> BossDefinition:
    """Return the biome boss, validating its floor-scoped call."""
    if type(floor) is not int or floor < 1:
        raise ValueError("Boss floor must be a positive integer")
    try:
        return BOSS_BY_BIOME[biome]
    except KeyError as error:
        raise ValueError(
            f"No boss is configured for biome: {biome}"
        ) from error


def boss_health_for_floor(boss: BossDefinition, floor: int) -> int:
    """Scale bosses faster than the player's level to pressure later floors."""
    if type(floor) is not int or floor < 1:
        raise ValueError("Boss floor must be a positive integer")
    return boss.base_health + floor * 3


def boss_phase_for_health(
        boss: BossDefinition, health: int, maximum_health: int
        ) -> BossPhase:
    """Choose the deepest phase whose health threshold has been crossed."""
    if (type(maximum_health) is not int or maximum_health < 1
            or type(health) is not int
            or not 0 <= health <= maximum_health):
        raise ValueError("Boss health values are invalid")
    for phase in reversed(boss.phases):
        if health / maximum_health <= phase.health_threshold:
            return phase
    return boss.phases[0]


def apply_boss_phase(
        intent: EnemyIntent, phase: BossPhase
        ) -> EnemyIntent:
    """Scale a telegraphed boss attack for its current phase."""
    return EnemyIntent(
        f"{phase.name}: {intent.name}",
        intent.minimum_damage,
        intent.maximum_damage + phase.damage_bonus,
        min(1.0, intent.poison_chance + phase.poison_bonus),
        intent.affinity,
    )
