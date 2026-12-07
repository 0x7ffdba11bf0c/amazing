"""Secret-room placement using existing maze dead ends."""

import random

from dungeon.biomes import derive_subseed
from dungeon.rooms import Cell, WALLS


def secret_room_positions(
        grid: list[list[int]], entry: Cell, exit_: Cell, root_seed: int,
        floor: int, occupied: set[Cell] | None = None,
        limit: int = 1) -> tuple[Cell, ...]:
    """Choose deterministic dead ends as hidden rooms without opening walls."""
    if type(limit) is not int or limit < 0:
        raise ValueError("Secret-room limit must be a non-negative integer")
    blocked = set(occupied or ())
    candidates = []
    for y, row in enumerate(grid):
        for x, walls in enumerate(row):
            position = (x, y)
            if position in (entry, exit_) or position in blocked:
                continue
            if sum(not walls & wall for wall in WALLS) == 1:
                candidates.append(position)
    rng = random.Random(derive_subseed(root_seed, floor, "secrets"))
    rng.shuffle(candidates)
    return tuple(candidates[:limit])
