"""Room markers layered over, but never rewriting, maze cells."""

import random
from dataclasses import dataclass

from dungeon.biomes import derive_subseed

Cell = tuple[int, int]
WALLS = (1, 2, 4, 8)
ROOM_KINDS = ("sanctuary", "armory", "observatory")


@dataclass(frozen=True)
class RoomMarker:
    kind: str
    position: Cell


@dataclass(frozen=True)
class RoomOutcome:
    health: int = 0
    credits: int = 0
    experience: int = 0
    potions: int = 0
    bombs: int = 0
    reveal_map: bool = False


ROOM_OUTCOMES = {
    ("sanctuary", "rest"): RoomOutcome(health=2),
    ("sanctuary", "meditate"): RoomOutcome(experience=8),
    ("armory", "potion"): RoomOutcome(potions=1),
    ("armory", "bomb"): RoomOutcome(bombs=1),
    ("armory", "credits"): RoomOutcome(credits=3),
    ("observatory", "study"): RoomOutcome(experience=12),
    ("observatory", "reveal"): RoomOutcome(reveal_map=True),
}


def resolve_room_outcome(kind: str, choice: str) -> RoomOutcome:
    """Resolve a single interaction with a marked dungeon room."""
    if kind in ROOM_KINDS and choice == "leave":
        return RoomOutcome()
    try:
        return ROOM_OUTCOMES[(kind, choice)]
    except KeyError as error:
        raise ValueError(
            f"Unknown room interaction: {kind}/{choice}"
        ) from error


def room_markers(
        grid: list[list[int]], entry: Cell, exit_: Cell, root_seed: int,
        floor: int, occupied: set[Cell] | None = None,
        limit: int = 3) -> tuple[RoomMarker, ...]:
    """Mark open junctions as themed rooms without altering the maze."""
    if type(limit) is not int or limit < 0:
        raise ValueError("Room limit must be a non-negative integer")
    blocked = set(occupied or ())
    candidates = []
    for y, row in enumerate(grid):
        for x, walls in enumerate(row):
            position = (x, y)
            if position in (entry, exit_) or position in blocked:
                continue
            degree = sum(not walls & wall for wall in WALLS)
            if degree >= 3:
                candidates.append(position)
    rng = random.Random(derive_subseed(root_seed, floor, "rooms"))
    rng.shuffle(candidates)
    return tuple(
        RoomMarker(ROOM_KINDS[index % len(ROOM_KINDS)], position)
        for index, position in enumerate(candidates[:limit])
    )
