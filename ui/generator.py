"""Viewport helpers and rendering for the interactive maze generator."""

from dataclasses import dataclass
from typing import Any, Optional

from game_ui import GothicUI, PALETTE, pygame
from maze_generator import Cell, Grid, MazeGenerator


@dataclass(frozen=True)
class GeneratorLayout:
    viewport: tuple[int, int, int, int]
    board_x: int
    board_y: int
    cell_size: int
    columns: int
    rows: int

    def cell_at(self, point: tuple[int, int]) -> Optional[Cell]:
        """Map a screen point to a visible maze cell, if one is under it."""
        view_x, view_y, view_width, view_height = self.viewport
        if not (
                view_x <= point[0] < view_x + view_width
                and view_y <= point[1] < view_y + view_height):
            return None
        x = (point[0] - self.board_x) // self.cell_size
        y = (point[1] - self.board_y) // self.cell_size
        if 0 <= x < self.columns and 0 <= y < self.rows:
            return x, y
        return None


def generator_layout(
        screen_size: tuple[int, int], grid_size: tuple[int, int],
        zoom: float, pan: tuple[int, int]) -> GeneratorLayout:
    """Compute a clamped, centered maze viewport for zoom and panning."""
    screen_width, screen_height = screen_size
    columns, rows = grid_size
    if (screen_width < 1 or screen_height < 1 or columns < 1 or rows < 1
            or not 0.5 <= zoom <= 3.0
            or any(type(offset) is not int for offset in pan)):
        raise ValueError("Maze generator viewport inputs are invalid")
    viewport = (18, 102, screen_width - 36, screen_height - 156)
    view_x, view_y, view_width, view_height = viewport
    if view_width < 1 or view_height < 1:
        raise ValueError("Window is too small for the generator viewport")
    base_cell = max(
        8,
        min((view_width - 20) // columns, (view_height - 20) // rows)
    )
    cell_size = max(8, min(80, int(base_cell * zoom)))
    board_width = columns * cell_size
    board_height = rows * cell_size

    if board_width <= view_width:
        board_x = view_x + (view_width - board_width) // 2
    else:
        board_x = view_x + max(view_width - board_width,
                               min(0, pan[0]))
    if board_height <= view_height:
        board_y = view_y + (view_height - board_height) // 2
    else:
        board_y = view_y + max(view_height - board_height,
                               min(0, pan[1]))
    return GeneratorLayout(
        viewport, board_x, board_y, cell_size, columns, rows
    )


def draw_generator_preview(
        ui: GothicUI, screen: Any, grid: Grid, entry: Cell, exit_: Cell,
        solution: list[Cell], seed: int, algorithm: str, zoom: float,
        pan: tuple[int, int], show_coordinates: bool, show_solution: bool,
        room_cells: set[Cell], status: str,
        comparison: Optional[str] = None) -> GeneratorLayout:
    """Render a zoomable preview and return its input hit-test layout."""
    if pygame is None:
        raise RuntimeError("Pygame is required to render the generator")
    width, height = screen.get_size()
    layout = generator_layout(
        (width, height), (len(grid[0]), len(grid)), zoom, pan
    )
    ui.draw_menu_background(screen, 1 / 60)
    ui.text(
        screen, "GENERATEUR DE LABYRINTHES", (24, 22), 20,
        PALETTE["gold"], True, True
    )
    ui.text(
        screen,
        f"{len(grid[0])} x {len(grid)}  |  SEED {seed}  |  "
        f"{algorithm.upper()}  |  ZOOM {zoom:.1f}x",
        (24, 54), 12, PALETTE["ivory"], True
    )
    view_rect = pygame.Rect(*layout.viewport)
    ui.draw_panel(
        screen, view_rect.inflate(12, 12), "stone"
    )
    previous_clip = screen.get_clip()
    screen.set_clip(view_rect)
    ui.draw_maze_board(
        screen, grid, (layout.board_x, layout.board_y), layout.cell_size, 0,
        None, MazeGenerator.N, MazeGenerator.W,
        MazeGenerator.E, MazeGenerator.S
    )

    def center(cell: Cell) -> tuple[int, int]:
        return (
            layout.board_x + cell[0] * layout.cell_size
            + layout.cell_size // 2,
            layout.board_y + cell[1] * layout.cell_size
            + layout.cell_size // 2,
        )

    if show_solution and len(solution) > 1:
        pygame.draw.lines(
            screen, PALETTE["gold"], False,
            [center(cell) for cell in solution],
            max(2, layout.cell_size // 8)
        )
    marker_radius = max(4, layout.cell_size // 4)
    pygame.draw.circle(
        screen, PALETTE["cold"], center(entry), marker_radius
    )
    pygame.draw.circle(
        screen, PALETTE["gold"], center(exit_), marker_radius, 2
    )
    for cell in room_cells:
        cell_rect = pygame.Rect(
            layout.board_x + cell[0] * layout.cell_size + 2,
            layout.board_y + cell[1] * layout.cell_size + 2,
            max(1, layout.cell_size - 4),
            max(1, layout.cell_size - 4),
        )
        pygame.draw.rect(screen, PALETTE["mystic"], cell_rect, 2)

    if show_coordinates and layout.cell_size >= 18:
        step = 1 if layout.cell_size >= 28 else 4
        for y in range(0, layout.rows, step):
            for x in range(0, layout.columns, step):
                ui.text(
                    screen, f"{x},{y}",
                    (layout.board_x + x * layout.cell_size + 2,
                     layout.board_y + y * layout.cell_size + 2),
                    min(10, max(8, layout.cell_size // 3)),
                    PALETTE["ivory"]
                )
    screen.set_clip(previous_clip)

    ui.text(
        screen, status, (24, height - 46), 11, PALETTE["ivory"]
    )
    ui.text(
        screen,
        "Fleches: taille | clic droit: deplacer | roue/+/-: zoom | "
        "C: coord. | "
        "A: algorithme | V: comparer | I: importer | O: salles | "
        "clic: marquer | S: exporter | B: salles",
        (24, height - 24), 9, PALETTE["muted"]
    )
    if comparison:
        ui.text(
            screen, comparison, (width - 300, height - 46), 10,
            PALETTE["gold"], True
        )
    return layout


def format_room_markers(room_cells: set[Cell]) -> str:
    """Serialize room tool selections in stable row-major order."""
    return "".join(
        f"{x},{y}\n" for x, y in sorted(
            room_cells, key=lambda cell: (cell[1], cell[0])
        )
    )
