"""Validated elemental relationships for attacks and creature content."""

from dataclasses import dataclass
from pathlib import Path

from content.registry import ContentValidationError, load_json_registry


@dataclass(frozen=True)
class AffinityDefinition:
    key: str
    biomes: tuple[str, ...]
    strong_against: frozenset[str]
    resistant_to: frozenset[str]
    immune_to: frozenset[str]


AFFINITY_FIELDS = (
    "key", "biomes", "strong_against", "resistant_to", "immune_to",
)
AFFINITY_TYPES = {
    "key": str,
    "biomes": list,
    "strong_against": list,
    "resistant_to": list,
    "immune_to": list,
}
AFFINITY_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "affinities.json",
    AFFINITY_FIELDS,
    field_types=AFFINITY_TYPES,
)
AFFINITIES = {
    str(item["key"]): AffinityDefinition(
        str(item["key"]),
        tuple(str(biome) for biome in item["biomes"]),
        frozenset(str(key) for key in item["strong_against"]),
        frozenset(str(key) for key in item["resistant_to"]),
        frozenset(str(key) for key in item["immune_to"]),
    )
    for item in AFFINITY_DATA
}
if "neutral" not in AFFINITIES:
    raise ContentValidationError("The neutral affinity must be configured")

BIOME_AFFINITIES: dict[str, str] = {}
for affinity in AFFINITIES.values():
    for biome in affinity.biomes:
        if biome in BIOME_AFFINITIES:
            raise ContentValidationError(
                f"Biome {biome} has multiple combat affinities"
            )
        BIOME_AFFINITIES[biome] = affinity.key
    relations = (
        affinity.strong_against
        | affinity.resistant_to
        | affinity.immune_to
    )
    unknown = relations - AFFINITIES.keys()
    if unknown:
        raise ContentValidationError(
            f"{affinity.key} references unknown affinities: "
            f"{', '.join(sorted(unknown))}"
        )


def get_affinity(key: str) -> AffinityDefinition:
    """Return one registered affinity or reject unknown content."""
    try:
        return AFFINITIES[key]
    except KeyError as error:
        raise ValueError(f"Unknown combat affinity: {key}") from error


def affinity_for_biome(biome: str) -> str:
    """Resolve the configured default creature affinity for a biome."""
    return BIOME_AFFINITIES.get(biome, "neutral")


def damage_multiplier(attack_affinity: str, target_affinity: str) -> float:
    """Resolve immunity first, then strength, then resistance."""
    attack = get_affinity(attack_affinity)
    target = get_affinity(target_affinity)
    if attack.key in target.immune_to:
        return 0.0
    if target.key in attack.strong_against:
        return 2.0
    if attack.key in target.resistant_to:
        return 0.5
    return 1.0


def weaknesses_for(target_affinity: str) -> tuple[str, ...]:
    """Return all configured affinities that deal super-effective damage."""
    get_affinity(target_affinity)
    return tuple(
        key for key, affinity in AFFINITIES.items()
        if target_affinity in affinity.strong_against
    )
