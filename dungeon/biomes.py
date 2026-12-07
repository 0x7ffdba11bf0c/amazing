"""Deterministic biome selection and names for generated floors."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from content.registry import ContentValidationError, load_json_registry


@dataclass(frozen=True)
class Biome:
    key: str
    name: str
    accent: str
    event_epilogue: str
    enemy_telegraph_interval: int


BIOME_FIELDS = (
    "key", "name", "accent", "event_epilogue",
    "enemy_telegraph_interval",
)
BIOME_TYPES = {
    "key": str,
    "name": str,
    "accent": str,
    "event_epilogue": str,
    "enemy_telegraph_interval": int,
}
BIOME_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "biomes.json",
    BIOME_FIELDS,
    field_types=BIOME_TYPES,
)
BIOMES = tuple(
    Biome(
        str(definition["key"]),
        str(definition["name"]),
        str(definition["accent"]),
        str(definition["event_epilogue"]),
        int(definition["enemy_telegraph_interval"]),
    )
    for definition in BIOME_DATA
)
BIOMES_BY_KEY = {biome.key: biome for biome in BIOMES}
if not BIOMES:
    raise ContentValidationError("At least one biome must be configured")
if (any(not biome.event_epilogue for biome in BIOMES)
        or len({biome.event_epilogue for biome in BIOMES}) != len(BIOMES)):
    raise ContentValidationError(
        "Each biome must have a distinct event epilogue"
    )
if any(
        not 2 <= biome.enemy_telegraph_interval <= 7
        for biome in BIOMES):
    raise ContentValidationError(
        "Enemy telegraph intervals must be between two and seven turns"
    )


def derive_subseed(root_seed: int, floor: int, namespace: str) -> int:
    """Derive a stable seed without consuming the gameplay RNG stream."""
    if type(root_seed) is not int:
        raise ValueError("Root seed must be an integer")
    if type(floor) is not int or floor < 1:
        raise ValueError("Floor must be a positive integer")
    if not isinstance(namespace, str) or not namespace.strip():
        raise ValueError("Seed namespace must be a non-empty string")
    payload = f"{root_seed}:{floor}:{namespace}".encode("utf-8")
    return int.from_bytes(sha256(payload).digest()[:8], "big")


def biome_for_floor(root_seed: int, floor: int) -> Biome:
    """Pick a reproducible biome independently for each floor."""
    seed = derive_subseed(root_seed, floor, "biome")
    return BIOMES[seed % len(BIOMES)]


def get_biome(key: str) -> Biome:
    """Look up a configured biome by its stable key."""
    biome = BIOMES_BY_KEY.get(key)
    if biome is None:
        raise ValueError(f"Unknown biome: {key}")
    return biome
