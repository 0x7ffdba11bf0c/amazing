"""Small deterministic movement behaviors for dungeon monsters."""

import random

from maze_generator import Cell, Grid, MazeGenerator

MONSTER_MOVE_INTERVAL_SECONDS = 0.9


def wander_monsters(
        grid: Grid, monsters: set[Cell], player: Cell,
        discovered: set[Cell], reserved: set[Cell], rng: random.Random,
        sprite_origins: dict[Cell, Cell] | None = None
        ) -> bool:
    """Move every revealed monster one open cell and preserve its identity."""
    occupied = set(monsters)
    positions = sorted(monsters)
    moved = False
    for x, y in positions:
        if (x, y) == player or (x, y) not in discovered:
            continue

        options = []
        for direction, (dx, dy) in MazeGenerator.DELTA.items():
            nx, ny = x + dx, y + dy
            destination = (nx, ny)
            if not (0 <= ny < len(grid) and 0 <= nx < len(grid[ny])):
                continue
            if grid[y][x] & direction:
                continue
            if grid[ny][nx] & MazeGenerator.OPP[direction]:
                continue
            if destination == player or destination not in discovered:
                continue
            if destination in occupied or destination in reserved:
                continue
            options.append(destination)

        if options:
            destination = rng.choice(options)
            occupied.remove((x, y))
            occupied.add(destination)
            monsters.remove((x, y))
            monsters.add(destination)
            moved = True
            if sprite_origins is not None:
                origin = sprite_origins.pop((x, y), (x, y))
                sprite_origins[destination] = origin
    return moved
