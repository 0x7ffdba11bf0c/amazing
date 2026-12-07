"""Reusable maze generation module for A-Maze-ing.

Cells are encoded with four wall bits:
North=1, East=2, South=4, West=8.
"""

from collections import deque
import random
from typing import Optional

WALL_N = 1
WALL_E = 2
WALL_S = 4
WALL_W = 8

Cell = tuple[int, int]
Grid = list[list[int]]


class MazeGenerator:
    """Generate reproducible mazes using randomized depth-first search."""

    N, E, S, W = WALL_N, WALL_E, WALL_S, WALL_W
    DELTA = {N: (0, -1), E: (1, 0), S: (0, 1), W: (-1, 0)}
    OPP = {N: S, E: W, S: N, W: E}

    # 7 columns by 5 rows; X cells are kept fully closed.
    PATTERN = (
        "X.. XXX",
        "X.. ..X",
        "XXX XXX",
        "..X X..",
        "..X XXX",
    )

    @classmethod
    def pattern_cells(cls, width: int, height: int) -> set[Cell]:
        """Return the centered cells occupied by the 42 pattern."""
        ph = len(cls.PATTERN)
        pw = len(cls.PATTERN[0])
        if width < pw + 2 or height < ph + 2:
            return set()
        ox = (width - pw) // 2
        oy = (height - ph) // 2
        return {
            (ox + x, oy + y)
            for y, line in enumerate(cls.PATTERN)
            for x, char in enumerate(line)
            if char == "X"
        }

    @classmethod
    def _neighbors(cls, x: int, y: int, width: int, height: int,
                   blocked: set[Cell]) -> list[tuple[int, int, int]]:
        """Return valid unblocked neighbors as (direction, x, y)."""
        result = []
        for direction, (dx, dy) in cls.DELTA.items():
            nx, ny = x + dx, y + dy
            if (0 <= nx < width and 0 <= ny < height
                    and (nx, ny) not in blocked):
                result.append((direction, nx, ny))
        return result

    @classmethod
    def generate(
        cls,
        width: int,
        height: int,
        seed: Optional[int] = None,
        entry: Cell = (0, 0),
        exit_: Optional[Cell] = None,
        perfect: bool = True,
        no_dead_ends: bool = False,
        algorithm: str = "dfs",
    ) -> tuple[Grid, Cell, Cell]:
        """Generate a connected maze and return (grid, entry, exit).

        In perfect mode, the traversable graph is a spanning tree.
        In Pac-Man mode, extra edges create multiple loops.
        no_dead_ends adds every available edge needed to remove degree-one
        cells; it raises ValueError if the geometry makes that impossible.
        """
        if width < 2 or height < 2:
            raise ValueError("Maze dimensions must both be at least 2")
        if algorithm not in ("dfs", "prim"):
            raise ValueError(f"Unknown maze algorithm: {algorithm}")
        if exit_ is None:
            exit_ = (width - 1, height - 1)
        for label, point in (("ENTRY", entry), ("EXIT", exit_)):
            if (len(point) != 2 or not
                    (0 <= point[0] < width and 0 <= point[1] < height)):
                raise ValueError(f"{label} is outside the maze")
        if entry == exit_:
            raise ValueError("ENTRY and EXIT must be different")

        rng = random.Random(seed)
        blocked = cls.pattern_cells(width, height)
        if entry in blocked or exit_ in blocked:
            raise ValueError("ENTRY/EXIT cannot overlap the 42 pattern")

        # Every pattern cell remains fully closed. Other cells form the graph.
        grid = [[15 for _ in range(width)] for _ in range(height)]
        free = {(x, y) for y in range(height) for x in range(width)
                if (x, y) not in blocked}
        if entry not in free or exit_ not in free:
            raise ValueError("ENTRY/EXIT is not traversable")

        # Check that the free-cell graph is connected before carving.
        reached = {entry}
        queue = deque([entry])
        while queue:
            x, y = queue.popleft()
            for _, nx, ny in cls._neighbors(x, y, width, height, blocked):
                if (nx, ny) not in reached:
                    reached.add((nx, ny))
                    queue.append((nx, ny))
        if reached != free:
            raise ValueError(
                "The 42 pattern disconnects this grid; choose another size"
            )

        visited = {entry}
        if algorithm == "dfs":
            stack = [entry]
            while stack:
                x, y = stack[-1]
                options = [
                    (d, nx, ny)
                    for d, nx, ny in cls._neighbors(
                        x, y, width, height, blocked
                    )
                    if (nx, ny) not in visited
                ]
                if not options:
                    stack.pop()
                    continue
                direction, nx, ny = rng.choice(options)
                grid[y][x] &= ~direction
                grid[ny][nx] &= ~cls.OPP[direction]
                visited.add((nx, ny))
                stack.append((nx, ny))
        else:
            frontier = [
                (direction, entry[0], entry[1], nx, ny)
                for direction, nx, ny in cls._neighbors(
                    entry[0], entry[1], width, height, blocked
                )
            ]
            while frontier:
                index = rng.randrange(len(frontier))
                direction, x, y, nx, ny = frontier.pop(index)
                if (nx, ny) in visited:
                    continue
                grid[y][x] &= ~direction
                grid[ny][nx] &= ~cls.OPP[direction]
                visited.add((nx, ny))
                frontier.extend(
                    (next_direction, nx, ny, next_x, next_y)
                    for next_direction, next_x, next_y in cls._neighbors(
                        nx, ny, width, height, blocked
                    )
                    if (next_x, next_y) not in visited
                )

        if not perfect:
            # Open several additional edges, not just one, to create loops.
            candidates = []
            for y in range(height):
                for x in range(width):
                    if (x, y) in blocked:
                        continue
                    for direction in (cls.E, cls.S):
                        dx, dy = cls.DELTA[direction]
                        nx, ny = x + dx, y + dy
                        if (0 <= nx < width and 0 <= ny < height
                                and (nx, ny) not in blocked
                                and grid[y][x] & direction):
                            candidates.append((x, y, direction, nx, ny))
            rng.shuffle(candidates)
            loop_count = max(2, (len(free) // 15))
            for x, y, direction, nx, ny in candidates[:loop_count]:
                grid[y][x] &= ~direction
                grid[ny][nx] &= ~cls.OPP[direction]

            if no_dead_ends:
                # Add edges until every traversable cell has degree >= 2.
                # This may also create additional loops, as intended.
                changed = True
                while changed:
                    changed = False
                    for x, y in sorted(free, key=lambda p: (p[1], p[0])):
                        degree = 4 - grid[y][x].bit_count()
                        if degree >= 2:
                            continue
                        closed = [
                            (d, nx, ny)
                            for d, nx, ny in cls._neighbors(
                                x, y, width, height, blocked
                            )
                            if grid[y][x] & d
                        ]
                        if closed:
                            d, nx, ny = rng.choice(closed)
                            grid[y][x] &= ~d
                            grid[ny][nx] &= ~cls.OPP[d]
                            changed = True
                dead_ends = [
                    (x, y) for x, y in free
                    if 4 - grid[y][x].bit_count() == 1
                ]
                if dead_ends:
                    raise ValueError(
                        "No-dead-ends bonus is impossible for this layout"
                    )

        return grid, entry, exit_

    @classmethod
    def parse_export(cls, contents: str) -> tuple[Grid, Cell, Cell]:
        """Parse and validate the legacy hexadecimal export format."""
        lines = contents.splitlines()
        try:
            separator = lines.index("")
        except ValueError as error:
            raise ValueError("Maze export is missing its metadata separator") \
                from error
        rows = lines[:separator]
        metadata = [
            line.strip() for line in lines[separator + 1:] if line.strip()
        ]
        if not rows or len(metadata) != 3:
            raise ValueError("Maze export rows or metadata are incomplete")
        width = len(rows[0])
        height = len(rows)
        if not 2 <= width <= 40 or not 2 <= height <= 30:
            raise ValueError(
                "Imported maze dimensions are outside 2..40 x 2..30"
            )
        if any(len(row) != width for row in rows):
            raise ValueError("Maze export rows have inconsistent widths")
        if any(character not in "0123456789abcdefABCDEF"
               for row in rows for character in row):
            raise ValueError("Maze export contains a non-hexadecimal wall bit")
        grid = [[int(character, 16) for character in row] for row in rows]

        def parse_cell(value: str) -> Cell:
            parts = value.split(",")
            if len(parts) != 2:
                raise ValueError("Maze coordinates must use x,y notation")
            try:
                point = (int(parts[0]), int(parts[1]))
            except ValueError as error:
                raise ValueError(
                    "Maze coordinates must be integers"
                ) from error
            if not (0 <= point[0] < width and 0 <= point[1] < height):
                raise ValueError(
                    "Imported maze coordinates are out of bounds"
                )
            return point

        entry = parse_cell(metadata[0])
        exit_ = parse_cell(metadata[1])
        if entry == exit_:
            raise ValueError("Imported maze ENTRY and EXIT must differ")
        for y, row in enumerate(grid):
            for x, walls in enumerate(row):
                if walls > 15:
                    raise ValueError(
                        "Imported maze contains invalid wall bits"
                    )
                for direction, (dx, dy) in cls.DELTA.items():
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < width and 0 <= ny < height):
                        if not walls & direction:
                            raise ValueError(
                                "Imported maze has an open border"
                            )
                        continue
                    neighbor_wall = grid[ny][nx] & cls.OPP[direction]
                    if bool(walls & direction) != bool(neighbor_wall):
                        raise ValueError(
                            "Imported maze walls are not reciprocal"
                        )
        path = cls.shortest_path(grid, entry, exit_)
        if not path:
            raise ValueError("Imported maze ENTRY and EXIT are disconnected")
        expected_directions = []
        for first, second in zip(path, path[1:]):
            delta = (second[0] - first[0], second[1] - first[1])
            expected_directions.append({
                (0, -1): "N", (1, 0): "E",
                (0, 1): "S", (-1, 0): "W",
            }[delta])
        if metadata[2].upper() != "".join(expected_directions):
            raise ValueError("Imported maze solution does not match its walls")
        return grid, entry, exit_

    @classmethod
    def shortest_path(cls, grid: Grid, entry: Cell,
                      exit_: Cell) -> list[Cell]:
        """Return a shortest path using breadth-first search."""
        height = len(grid)
        if height == 0:
            return []
        width = len(grid[0])
        if not (0 <= entry[0] < width and 0 <= entry[1] < height):
            return []
        previous: dict[Cell, Optional[Cell]] = {entry: None}
        queue = deque([entry])
        while queue:
            x, y = queue.popleft()
            if (x, y) == exit_:
                break
            for direction, (dx, dy) in cls.DELTA.items():
                nx, ny = x + dx, y + dy
                if (0 <= nx < width and 0 <= ny < height
                        and not grid[y][x] & direction
                        and (nx, ny) not in previous):
                    previous[(nx, ny)] = (x, y)
                    queue.append((nx, ny))
        if exit_ not in previous:
            return []
        path: list[Cell] = []
        current: Optional[Cell] = exit_
        while current is not None:
            path.append(current)
            current = previous[current]
        return list(reversed(path))
