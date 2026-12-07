"""Maze configuration and generation utilities."""

from __future__ import annotations

from typing import TypedDict
from maze_generator import MazeGenerator, Grid, Cell


class MazeConfig(TypedDict):
    WIDTH: int
    HEIGHT: int
    ENTRY: Cell
    EXIT: Cell
    OUTPUT_FILE: str
    PERFECT: bool
    SEED: int
    NO_DEAD_ENDS: bool


def load_config(filename: str) -> MazeConfig:
    """Read KEY=VALUE configuration and validate required fields."""
    values: dict[str, str] = {}
    with open(filename, "r", encoding="utf-8") as file:
        for line_number, raw in enumerate(file, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise ValueError(
                    f"Invalid config syntax at line {line_number}"
                )
            key, value = (part.strip() for part in line.split("=", 1))
            if not key or not value:
                raise ValueError(f"Empty key/value at line {line_number}")
            if key in values:
                raise ValueError(f"Duplicate configuration key: {key}")
            values[key] = value

    required = ("WIDTH", "HEIGHT", "ENTRY", "EXIT",
                "OUTPUT_FILE", "PERFECT")
    missing = [key for key in required if key not in values]
    if missing:
        raise ValueError("Missing configuration keys: " + ", ".join(missing))

    def coordinate(key: str) -> Cell:
        parts = values[key].split(",")
        if len(parts) != 2:
            raise ValueError(f"{key} must have format x,y")
        try:
            return int(parts[0].strip()), int(parts[1].strip())
        except ValueError as error:
            raise ValueError(
                f"{key} must contain integer coordinates"
            ) from error

    perfect_text = values["PERFECT"].lower()
    if perfect_text not in ("true", "false"):
        raise ValueError("PERFECT must be True or False")

    seed_text = values.get("SEED", "42")
    try:
        seed = int(seed_text)
        width = int(values["WIDTH"])
        height = int(values["HEIGHT"])
    except ValueError as error:
        raise ValueError("WIDTH, HEIGHT and SEED must be integers") from error

    no_dead_text = values.get("NO_DEAD_ENDS", "False").lower()
    if no_dead_text not in ("true", "false"):
        raise ValueError("NO_DEAD_ENDS must be True or False")

    if width <= 0 or height <= 0:
        raise ValueError("WIDTH and HEIGHT must be positive")

    return {
        "WIDTH": width,
        "HEIGHT": height,
        "ENTRY": coordinate("ENTRY"),
        "EXIT": coordinate("EXIT"),
        "OUTPUT_FILE": values["OUTPUT_FILE"],
        "PERFECT": perfect_text == "true",
        "SEED": seed,
        "NO_DEAD_ENDS": no_dead_text == "true",
    }


def validate_maze(grid: Grid) -> bool:
    """Check cell values, outer walls and reciprocal shared walls."""
    if not grid or not grid[0]:
        return False
    height, width = len(grid), len(grid[0])
    if any(len(row) != width for row in grid):
        return False
    for y, row in enumerate(grid):
        for x, cell in enumerate(row):
            if not 0 <= cell <= 15:
                return False
            if y == 0 and not cell & MazeGenerator.N:
                return False
            if x == 0 and not cell & MazeGenerator.W:
                return False
            if y == height - 1 and not cell & MazeGenerator.S:
                return False
            if x == width - 1 and not cell & MazeGenerator.E:
                return False
            for direction, (dx, dy) in MazeGenerator.DELTA.items():
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height:
                    wall = bool(cell & direction)
                    other = bool(
                        grid[ny][nx] & MazeGenerator.OPP[direction]
                    )
                    if wall != other:
                        return False
    return True


def path_to_directions(path: list[Cell]) -> str:
    """Convert consecutive cells into N/E/S/W movement letters."""
    directions = {(0, -1): "N", (1, 0): "E",
                  (0, 1): "S", (-1, 0): "W"}
    result = []
    for first, second in zip(path, path[1:]):
        delta = (second[0] - first[0], second[1] - first[1])
        if delta not in directions:
            raise ValueError("Path contains non-adjacent cells")
        result.append(directions[delta])
    return "".join(result)


def export_maze(filename: str, grid: Grid, entry: Cell, exit_: Cell) -> None:
    """Write hexadecimal rows, entry, exit and shortest path."""
    path = MazeGenerator.shortest_path(grid, entry, exit_)
    if not path:
        raise ValueError("No path exists between ENTRY and EXIT")
    with open(filename, "w", encoding="utf-8", newline="\n") as file:
        for row in grid:
            file.write("".join(format(cell, "X") for cell in row) + "\n")
        file.write("\n")
        file.write(f"{entry[0]},{entry[1]}\n")
        file.write(f"{exit_[0]},{exit_[1]}\n")
        file.write(path_to_directions(path) + "\n")


def create_maze(
    config: MazeConfig, seed: int
) -> tuple[Grid, Cell, Cell]:
    """Generate, validate and export one maze."""
    width = int(config["WIDTH"])
    height = int(config["HEIGHT"])
    entry = config["ENTRY"]
    exit_ = config["EXIT"]
    if not isinstance(entry, tuple) or not isinstance(exit_, tuple):
        raise ValueError("Invalid coordinates")
    grid, actual_entry, actual_exit = MazeGenerator.generate(
        width, height, seed, entry, exit_,
        bool(config["PERFECT"]), bool(config["NO_DEAD_ENDS"])
    )
    if not validate_maze(grid):
        raise ValueError("Generated maze failed wall validation")
    export_maze(str(config["OUTPUT_FILE"]), grid, actual_entry, actual_exit)
    return grid, actual_entry, actual_exit
