"""Create deterministic content overlays for the legacy maze generator."""

from dataclasses import dataclass
import random

from dungeon.biomes import Biome, biome_for_floor, derive_subseed
from dungeon.events import DungeonEvent, place_floor_events
from dungeon.rooms import Cell, RoomMarker, room_markers
from dungeon.secrets import secret_room_positions


@dataclass(frozen=True)
class DungeonOverlay:
    biome: Biome
    rooms: tuple[RoomMarker, ...]
    secrets: tuple[Cell, ...]
    events: tuple[DungeonEvent, ...]


def floor_maze_side_length(
        root_seed: int, floor: int, base_size: int = 20) -> int:
    """Return a seeded, strictly increasing square-floor dimension."""
    if type(root_seed) is not int:
        raise ValueError("Root seed must be an integer")
    if type(floor) is not int or floor < 1:
        raise ValueError("Floor must be a positive integer")
    if type(base_size) is not int or base_size < 1:
        raise ValueError("Base maze size must be a positive integer")

    start = max(20, base_size)
    target = max(50, start + 9)
    gap_count = 9
    gap_total = target - start
    rng = random.Random(derive_subseed(root_seed, 1, "floor-maze-size"))
    cuts = sorted(rng.sample(range(1, gap_total), gap_count - 1))
    bounds = [0, *cuts, gap_total]
    increments = [
        bounds[index + 1] - bounds[index]
        for index in range(gap_count)
    ]

    if floor <= 10:
        return start + sum(increments[:floor - 1])

    size = target
    for current_floor in range(11, floor + 1):
        step_rng = random.Random(derive_subseed(
            root_seed, current_floor, "floor-maze-size-step"
        ))
        size += step_rng.randint(1, 3)
    return size


def generate_dungeon_overlay(
        grid: list[list[int]], entry: Cell, exit_: Cell, root_seed: int,
        floor: int, occupied: set[Cell] | None = None
        ) -> DungeonOverlay:
    """Generate themed content while leaving the source maze unchanged."""
    blocked = set(occupied or ())
    secrets = secret_room_positions(
        grid, entry, exit_, root_seed, floor, blocked
    )
    blocked.update(secrets)
    rooms = room_markers(
        grid, entry, exit_, root_seed, floor, blocked
    )
    blocked.update(room.position for room in rooms)
    events = place_floor_events(
        grid, entry, exit_, root_seed, floor, blocked, limit=3,
        guarantee_traveler=True
    )
    return DungeonOverlay(
        biome_for_floor(root_seed, floor), rooms, secrets, events
    )


def exclude_occupied_features(
        overlay: DungeonOverlay, occupied: set[Cell]
        ) -> DungeonOverlay:
    """Hide overlay markers that collide with entities in older saves."""
    return DungeonOverlay(
        overlay.biome,
        tuple(room for room in overlay.rooms
              if room.position not in occupied),
        tuple(secret for secret in overlay.secrets
              if secret not in occupied),
        tuple(event for event in overlay.events
              if event.position not in occupied),
    )
