"""Reusable maze rendering components."""

from __future__ import annotations

from typing import Any, Optional
from ui.components.surfaces import SurfaceComponents
from ui.runtime import pygame
from ui.sprite_assets import (
    CHEST_CLOSED,
    COIN,
    STAIRS_DOWN,
    STAIRS_UP,
    floor_sprite,
    map_monster_sprite,
    player_sprite,
)
from ui.themes import PALETTE


class MazeComponents(SurfaceComponents):
    def draw_maze_board(
            self, screen: Any, grid: list[list[int]],
            position: tuple[int, int], cell_size: int, theme: int,
            discovered: Optional[set[tuple[int, int]]],
            north: int, west: int, east: int, south: int,
            biome_key: str = "catacombs") -> None:
        """Cache maze art and redraw only the fog layer as it changes."""
        if pygame is None:
            return
        width, height = len(grid[0]), len(grid)
        grid_key = tuple(tuple(row) for row in grid)
        discovered_key = (
            None if discovered is None else frozenset(discovered)
        )
        key = (
            grid_key, cell_size, theme % 3, north, west, east, south,
            biome_key,
        )
        if key != self._maze_key:
            thickness = max(6, cell_size // 3)
            surface = pygame.Surface(
                (width * cell_size, height * cell_size), pygame.SRCALPHA
            )
            for y, row in enumerate(grid):
                for x, cell in enumerate(row):
                    px = x * cell_size
                    py = y * cell_size
                    self.draw_floor(
                        surface, (px, py), cell_size,
                        (x * 13 + y * 7) % 8, theme, biome_key
                    )
                    walls = (
                        (north, pygame.Rect(
                            px, py - thickness // 2, cell_size, thickness
                        )),
                        (west, pygame.Rect(
                            px - thickness // 2, py, thickness, cell_size
                        )),
                    )
                    for direction, wall_rect in walls:
                        if cell & direction:
                            self.draw_wall(
                                surface, wall_rect, x * 7 + y * 11, theme,
                                biome_key
                            )
                    if cell & east and x == width - 1:
                        self.draw_wall(
                            surface,
                            pygame.Rect(
                                px + cell_size - thickness // 2, py,
                                thickness, cell_size
                            ),
                            x * 7 + y * 11 + 1, theme, biome_key
                        )
                    if cell & south and y == height - 1:
                        self.draw_wall(
                            surface,
                            pygame.Rect(
                                px, py + cell_size - thickness // 2,
                                cell_size, thickness
                            ),
                            x * 7 + y * 11 + 2, theme, biome_key
                        )
            self._maze_key = key
            self._maze_surface = surface
            self._fog_key = None

        if discovered_key is None:
            self._fog_key = (key, None)
            self._fog_surface = None
        elif self._fog_key != (key, discovered_key):
            thickness = max(6, cell_size // 3)
            fog = pygame.Surface(
                (width * cell_size, height * cell_size)
            )
            fog.fill(PALETTE["void"])
            fog.set_colorkey(PALETTE["void"])
            for y in range(height):
                x = 0
                while x < width:
                    if (x, y) not in discovered_key:
                        run_start = x
                        while (x < width
                               and (x, y) not in discovered_key):
                            x += 1
                        pygame.draw.rect(
                            fog, PALETTE["charcoal"],
                            (run_start * cell_size, y * cell_size,
                             (x - run_start) * cell_size, cell_size)
                        )
                        continue

                    cell = grid[y][x]
                    px = x * cell_size
                    py = y * cell_size
                    self.draw_floor(
                        fog, (px, py), cell_size,
                        (x * 13 + y * 7) % 8, theme, biome_key
                    )
                    walls = (
                        (north, pygame.Rect(
                            px, py - thickness // 2, cell_size, thickness
                        )),
                        (west, pygame.Rect(
                            px - thickness // 2, py, thickness, cell_size
                        )),
                    )
                    for direction, wall_rect in walls:
                        if cell & direction:
                            self.draw_wall(
                                fog, wall_rect, x * 7 + y * 11, theme,
                                biome_key
                            )
                    east_unknown = (
                        x + 1 < width
                        and (x + 1, y) not in discovered_key
                    )
                    if cell & east and (x == width - 1 or east_unknown):
                        self.draw_wall(
                            fog,
                            pygame.Rect(
                                px + cell_size - thickness // 2, py,
                                thickness, cell_size
                            ),
                            x * 7 + y * 11 + 1, theme, biome_key
                        )
                    south_unknown = (
                        y + 1 < height
                        and (x, y + 1) not in discovered_key
                    )
                    if cell & south and (y == height - 1 or south_unknown):
                        self.draw_wall(
                            fog,
                            pygame.Rect(
                                px, py + cell_size - thickness // 2,
                                cell_size, thickness
                            ),
                            x * 7 + y * 11 + 2, theme, biome_key
                        )
                    x += 1
            self._fog_key = (key, discovered_key)
            self._fog_surface = fog
        destination = position
        screen.blit(self._maze_surface, destination)
        if discovered_key is not None:
            screen.blit(self._fog_surface, destination)
        thickness = max(6, cell_size // 3)
        outside = thickness // 2
        if outside:
            for x, cell in enumerate(grid[0]):
                point = (x, 0)
                if (discovered_key is None or point in discovered_key) \
                        and cell & north:
                    wall = self.wall_tile(
                        cell_size, thickness, x * 7, theme, biome_key
                    )
                    screen.blit(
                        wall, (position[0] + x * cell_size,
                               position[1] - outside),
                        pygame.Rect(0, 0, cell_size, outside)
                    )
            for y, row in enumerate(grid):
                point = (0, y)
                if (discovered_key is None or point in discovered_key) \
                        and row[0] & west:
                    wall = self.wall_tile(
                        thickness, cell_size, y * 11, theme, biome_key
                    )
                    screen.blit(
                        wall, (position[0] - outside,
                               position[1] + y * cell_size),
                        pygame.Rect(0, 0, outside, cell_size)
                    )
            for y, row in enumerate(grid):
                x = width - 1
                point = (x, y)
                if (discovered_key is None or point in discovered_key) \
                        and row[x] & east:
                    wall = self.wall_tile(
                        thickness, cell_size, x * 7 + y * 11 + 1, theme,
                        biome_key
                    )
                    screen.blit(
                        wall, (position[0] + width * cell_size,
                               position[1] + y * cell_size),
                        pygame.Rect(
                            outside, 0, thickness - outside, cell_size
                        )
                    )
            y = height - 1
            for x, cell in enumerate(grid[y]):
                point = (x, y)
                if (discovered_key is None or point in discovered_key) \
                        and cell & south:
                    wall = self.wall_tile(
                        cell_size, thickness, x * 7 + y * 11 + 2, theme,
                        biome_key
                    )
                    screen.blit(
                        wall, (position[0] + x * cell_size,
                               position[1] + height * cell_size),
                        pygame.Rect(
                            0, outside, cell_size, thickness - outside
                        )
                    )

    def draw_minimap(
            self, screen: Any, rect: Any, grid: list[list[int]],
            discovered: set[tuple[int, int]], player: tuple[int, int],
            entry: tuple[int, int], exit_: tuple[int, int],
            monsters: Optional[set[tuple[int, int]]] = None,
            treasures: Optional[set[tuple[int, int]]] = None,
            north: int = 1, east: int = 2, south: int = 4,
            west: int = 8,
            shops: Optional[set[tuple[int, int]]] = None,
            monster_sprite_origins: Optional[
                dict[tuple[int, int], tuple[int, int]]
            ] = None) -> None:
        width, height = len(grid[0]), len(grid)
        discovered_key = frozenset(discovered)
        key = (
            tuple(tuple(row) for row in grid), rect.width, rect.height,
            discovered_key, north, east, south, west, self.biome_key
        )
        if key != self._minimap_key:
            minimap = pygame.Surface((rect.width, rect.height))
            minimap.fill(PALETTE["void"])
            for y, row in enumerate(grid):
                top = y * rect.height // height
                bottom = (y + 1) * rect.height // height
                for x, cell in enumerate(row):
                    if (x, y) not in discovered_key:
                        continue
                    left = x * rect.width // width
                    right = (x + 1) * rect.width // width
                    tile = pygame.Rect(
                        left, top, max(1, right - left),
                        max(1, bottom - top)
                    )
                    cell_extent = min(tile.width, tile.height)
                    gutter = 1 if cell_extent >= 4 else 0
                    floor = tile.inflate(-2 * gutter, -2 * gutter)
                    if floor.width > 0 and floor.height > 0:
                        minimap.blit(
                            self.grade_texture(self.sprites.scaled(
                                floor_sprite(self.biome_key, x + y),
                                (floor.width, floor.height), x + y
                            ), self.biome_key),
                            floor.topleft
                        )
                    wall_width = max(1, cell_extent // 5)
                    wall_color = PALETTE["bronze"]
                    if cell & north:
                        pygame.draw.line(
                            minimap, wall_color, (left, top),
                            (right - 1, top), wall_width
                        )
                    if cell & east:
                        pygame.draw.line(
                            minimap, wall_color, (right - 1, top),
                            (right - 1, bottom - 1), wall_width
                        )
                    if cell & south:
                        pygame.draw.line(
                            minimap, wall_color, (left, bottom - 1),
                            (right - 1, bottom - 1), wall_width
                        )
                    if cell & west:
                        pygame.draw.line(
                            minimap, wall_color, (left, top),
                            (left, bottom - 1), wall_width
                        )
            pygame.draw.rect(
                minimap, PALETTE["bronze"],
                pygame.Rect(0, 0, rect.width, rect.height), 1
            )
            self._minimap_key = key
            self._minimap_surface = minimap
        screen.blit(self._minimap_surface, rect.topleft)
        markers = (
            (monsters or set(), "monster"),
            (treasures or set(), "treasure"),
            (shops or set(), "shop"),
            ({entry}, "entry"),
            ({exit_}, "exit"),
            ({player}, "player"),
        )
        for points, marker in markers:
            for point in points:
                if point not in discovered_key:
                    continue
                x, y = point
                left = rect.x + x * rect.width // width
                right = rect.x + (x + 1) * rect.width // width
                top = rect.y + y * rect.height // height
                bottom = rect.y + (y + 1) * rect.height // height
                px = (left + right) // 2
                py = (top + bottom) // 2
                maximum = max(3, min(12, max(right - left, bottom - top) * 2))
                if marker == "monster":
                    sprite_origin = (
                        monster_sprite_origins.get(point, point)
                        if monster_sprite_origins is not None else point
                    )
                    sprite = map_monster_sprite(
                        self.biome_key,
                        sprite_origin[0], sprite_origin[1]
                    )
                elif marker == "treasure":
                    sprite = CHEST_CLOSED
                elif marker == "entry":
                    sprite = STAIRS_UP
                elif marker == "exit":
                    sprite = STAIRS_DOWN
                elif marker == "shop":
                    sprite = COIN
                else:
                    sprite = player_sprite(self.player_class_key)
                self.blit_sprite(screen, sprite, (px, py), maximum)
