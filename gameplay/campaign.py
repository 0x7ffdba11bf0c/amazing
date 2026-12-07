"""Deterministic floor generation and transition support for run modes."""

from dataclasses import dataclass
import random
from typing import Optional

from dungeon.generator import (
    DungeonOverlay,
    exclude_occupied_features,
    floor_maze_side_length,
    generate_dungeon_overlay,
)
from inventory.inventory import Inventory
from gameplay.modes import MODES, floor_population
from maze_generator import Cell, Grid, MazeGenerator


@dataclass(frozen=True)
class GeneratedCampaignFloor:
    level: int
    width: int
    height: int
    entry: Cell
    exit: Cell
    pattern: set[Cell]
    grid: Grid
    monsters: set[Cell]
    treasures: set[Cell]
    overlay: DungeonOverlay


@dataclass(frozen=True)
class CampaignAdvance:
    floor: GeneratedCampaignFloor
    rng: random.Random
    health: int
    potions: int
    bombs: int


def random_floor_exit(width: int, height: int, entry: Cell,
                      pattern: set[Cell], seed: int,
                      floor: int) -> Cell:
    """Choose a reproducible, well-separated exit outside the 42 pattern."""
    if width < 2 or height < 2:
        raise ValueError("Floor dimensions must both be at least 2")
    if not (0 <= entry[0] < width and 0 <= entry[1] < height):
        raise ValueError("Floor entry is outside the maze")
    candidates = sorted(
        (x, y)
        for y in range(height)
        for x in range(width)
        if (x, y) != entry and (x, y) not in pattern
    )
    if not candidates:
        raise ValueError("Floor has no valid exit cells")
    minimum_distance = max(4, (width + height) // 4)
    distant_candidates = [
        point for point in candidates
        if abs(point[0] - entry[0]) + abs(point[1] - entry[1])
        >= minimum_distance
    ]
    if distant_candidates:
        candidates = distant_candidates
    rng = random.Random(seed * 7919 + floor * 313)
    return rng.choice(candidates)


def create_graphical_floor(width: int, height: int, entry: Cell,
                           exit_: Cell, floor: int, seed: int,
                           pattern: set[Cell],
                           root_seed: Optional[int] = None,
                           run_mode: str = "endless"
                           ) -> tuple[Grid, set[Cell], set[Cell]]:
    """Generate a seeded floor using the selected mode's population rules."""
    grid, _, _ = MazeGenerator.generate(
        width, height, seed=seed, entry=entry, exit_=exit_,
        perfect=False, no_dead_ends=False
    )
    available = {
        (x, y) for y in range(height) for x in range(width)
        if (x, y) not in pattern and (x, y) not in (entry, exit_)
    }
    overlay = generate_dungeon_overlay(
        grid, entry, exit_, seed if root_seed is None else root_seed, floor
    )
    feature_cells = set(overlay.secrets)
    feature_cells.update(room.position for room in overlay.rooms)
    feature_cells.update(event.position for event in overlay.events)
    available.difference_update(feature_cells)
    rng = random.Random(seed * 7919 + floor * 313)
    monster_count, treasure_count = floor_population(
        run_mode, floor, len(available)
    )
    monsters = set(rng.sample(sorted(available), k=monster_count))
    available -= monsters
    treasures = set(rng.sample(sorted(available), k=treasure_count))
    return grid, monsters, treasures


def create_floor_overlay_avoiding_entities(
        grid: Grid, entry: Cell, exit_: Cell, root_seed: int, floor: int,
        entities: set[Cell]) -> DungeonOverlay:
    """Keep normal placement stable; relocate only legacy collisions."""
    overlay = generate_dungeon_overlay(
        grid, entry, exit_, root_seed, floor
    )
    feature_cells = (
        set(overlay.secrets)
        | {room.position for room in overlay.rooms}
        | {event.position for event in overlay.events}
    )
    if feature_cells & entities:
        overlay = generate_dungeon_overlay(
            grid, entry, exit_, root_seed, floor, entities
        )
    return exclude_occupied_features(overlay, entities)


def generate_campaign_floor(
        root_seed: int, floor: int, base_size: int, entry: Cell,
        run_mode: str, previous_width: Optional[int] = None
        ) -> GeneratedCampaignFloor:
    """Generate the exact seeded layout used to start or advance a run."""
    width = floor_maze_side_length(root_seed, floor, base_size)
    if previous_width is not None:
        if type(previous_width) is not int or previous_width < 1:
            raise ValueError("Previous floor width must be positive")
        if floor < 2:
            raise ValueError("An initial floor cannot have a previous width")
        width = max(width, previous_width + 1)
    height = width
    pattern = MazeGenerator.pattern_cells(width, height)
    exit_ = random_floor_exit(
        width, height, entry, pattern, root_seed, floor
    )
    generation_seed = (
        root_seed if floor == 1 else root_seed + floor * 1001
    )
    grid, monsters, treasures = create_graphical_floor(
        width, height, entry, exit_, floor, generation_seed, pattern,
        root_seed=root_seed, run_mode=run_mode
    )
    overlay = create_floor_overlay_avoiding_entities(
        grid, entry, exit_, root_seed, floor, monsters | treasures
    )
    return GeneratedCampaignFloor(
        floor, width, height, entry, exit_, pattern, grid, monsters,
        treasures, overlay
    )


def advance_campaign_floor(
        root_seed: int, current_floor: int, current_width: int,
        base_size: int, entry: Cell, run_mode: str, health: int,
        max_health: int, potions: int, bombs: int) -> CampaignAdvance:
    """Create the next floor and apply its standard recovery supplies."""
    mode_definition = MODES.get(run_mode)
    if mode_definition is None:
        raise ValueError(f"Unknown game mode: {run_mode}")
    if type(current_floor) is not int or current_floor < 1:
        raise ValueError("Current floor must be a positive integer")
    if (mode_definition.floor_limit is not None
            and current_floor >= mode_definition.floor_limit):
        raise ValueError("The run has reached its floor limit")
    if (type(health) is not int or type(max_health) is not int
            or max_health < 1 or not 0 <= health <= max_health):
        raise ValueError("Campaign health values are invalid")
    generated = generate_campaign_floor(
        root_seed, current_floor + 1, base_size, entry, run_mode,
        previous_width=current_width
    )
    inventory = Inventory(potions, bombs)
    inventory = inventory.add_potions().add_bombs()
    next_floor = current_floor + 1
    return CampaignAdvance(
        generated,
        random.Random(root_seed * 7919 + next_floor * 313),
        min(max_health, health + 2),
        inventory.potions,
        inventory.bombs,
    )
