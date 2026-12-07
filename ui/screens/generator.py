"""Graphical maze generator screen."""

from __future__ import annotations

from ui.application import GAME_UI, pygame
from core.maze_config import export_maze
import random
import sys
from pathlib import Path
from typing import Any, Optional
from maze_generator import MazeGenerator, Grid, Cell
from ui.generator import (
    draw_generator_preview,
    format_room_markers,
    generator_layout,
)


def graphical_maze_generator(screen: Any, clock: Any,
                             initial_width: int,
                             initial_height: int) -> bool:
    """Edit a seeded maze with zoom, pan, import, comparison and room tools."""
    width = max(8, min(40, initial_width))
    height = max(8, min(30, initial_height))
    entry: Cell = (0, 0)
    exit_: Cell = (width - 1, height - 1)
    seed = 42
    seed_text = str(seed)
    editing_seed = False
    editing_import = False
    import_path_text = ""
    algorithm = "dfs"
    zoom = 1.0
    pan = (0, 0)
    show_coordinates = False
    show_solution = True
    mark_rooms = False
    room_cells: set[Cell] = set()
    comparing = False
    comparison: Optional[str] = None
    status = "G: generer | S: exporter | ECHAP: retour."

    def generate_preview() -> tuple[Grid, list[Cell]]:
        preview_grid, _, _ = MazeGenerator.generate(
            width, height, seed=seed, entry=entry, exit_=exit_,
            perfect=False, no_dead_ends=False, algorithm=algorithm
        )
        return preview_grid, MazeGenerator.shortest_path(
            preview_grid, entry, exit_
        )

    def update_comparison() -> None:
        nonlocal comparison
        if not comparing:
            comparison = None
            return
        alternate, _, _ = MazeGenerator.generate(
            width, height, seed=(seed + 1) % (2**31),
            entry=entry, exit_=exit_, perfect=False, algorithm=algorithm
        )
        alternate_path = MazeGenerator.shortest_path(
            alternate, entry, exit_
        )
        comparison = (
            f"Chemin seed {seed}: {len(solution)} | "
            f"seed+1: {len(alternate_path)} cases"
        )

    def clamp_pan() -> None:
        nonlocal pan
        layout = generator_layout(
            screen.get_size(), (width, height), zoom, pan
        )
        _, _, view_width, view_height = layout.viewport
        min_x = min(0, view_width - layout.columns * layout.cell_size)
        min_y = min(0, view_height - layout.rows * layout.cell_size)
        pan = (max(min_x, min(0, pan[0])),
               max(min_y, min(0, pan[1])))

    grid, solution = generate_preview()

    def regenerate_dimensions() -> None:
        nonlocal entry, exit_, grid, solution, room_cells, pan
        entry, exit_ = (0, 0), (width - 1, height - 1)
        grid, solution = generate_preview()
        room_cells = {
            point for point in room_cells
            if point[0] < width and point[1] < height
        }
        pan = (0, 0)
        update_comparison()

    while True:
        layout = draw_generator_preview(
            GAME_UI, screen, grid, entry, exit_, solution, seed, algorithm,
            zoom, pan, show_coordinates, show_solution, room_cells, status,
            comparison
        )
        pygame.display.flip()
        clock.tick(30)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return True
            if event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode(
                    (max(800, event.w), max(720, event.h)),
                    pygame.RESIZABLE
                )
                break
            if event.type == pygame.MOUSEMOTION:
                if len(event.buttons) >= 3 and event.buttons[2]:
                    pan = (pan[0] + event.rel[0],
                           pan[1] + event.rel[1])
                    clamp_pan()
                continue
            if event.type == pygame.MOUSEWHEEL:
                zoom = max(0.5, min(3.0, zoom + event.y * 0.25))
                clamp_pan()
                continue
            if event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1 and mark_rooms:
                    selected_cell = layout.cell_at(event.pos)
                    if selected_cell is not None:
                        if selected_cell in room_cells:
                            room_cells.remove(selected_cell)
                        else:
                            room_cells.add(selected_cell)
                        status = (
                            f"{len(room_cells)} salle(s) marquee(s)."
                        )
                continue
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_ESCAPE:
                return False
            if editing_seed:
                if event.key == pygame.K_RETURN:
                    seed = int(seed_text or "0")
                    seed = max(0, min(seed, 2**31 - 1))
                    seed_text = str(seed)
                    editing_seed = False
                    grid, solution = generate_preview()
                    pan = (0, 0)
                    update_comparison()
                    status = "Seed appliquee: generation reproductible."
                elif event.key == pygame.K_BACKSPACE:
                    seed_text = seed_text[:-1]
                elif event.unicode.isdigit() and len(seed_text) < 10:
                    seed_text += event.unicode
                continue
            if editing_import:
                if event.key == pygame.K_RETURN:
                    try:
                        imported = Path(
                            import_path_text.strip().strip('"')
                        ).expanduser().read_text(encoding="utf-8")
                        grid, entry, exit_ = MazeGenerator.parse_export(
                            imported
                        )
                        height, width = len(grid), len(grid[0])
                        solution = MazeGenerator.shortest_path(
                            grid, entry, exit_
                        )
                        room_cells.clear()
                        pan = (0, 0)
                        status = (
                            f"Import reussi: {width} x {height}."
                        )
                    except (OSError, UnicodeError, ValueError) as error:
                        print(f"Could not import maze: {error}",
                              file=sys.stderr)
                        status = (
                            "Echec import: verifier le chemin et le fichier."
                        )
                    editing_import = False
                    import_path_text = ""
                elif event.key == pygame.K_BACKSPACE:
                    import_path_text = import_path_text[:-1]
                elif event.unicode.isprintable() and len(
                        import_path_text) < 260:
                    import_path_text += event.unicode
                    status = f"Fichier: {import_path_text}"
                continue
            if event.key == pygame.K_t:
                editing_seed = True
                seed_text = ""
            elif event.key == pygame.K_i:
                editing_import = True
                import_path_text = ""
                status = "Saisis le chemin du fichier, puis Entree."
            elif event.key == pygame.K_LEFT:
                updated_width = max(8, width - 2)
                if updated_width != width:
                    width = updated_width
                    regenerate_dimensions()
            elif event.key == pygame.K_RIGHT:
                updated_width = min(40, width + 2)
                if updated_width != width:
                    width = updated_width
                    regenerate_dimensions()
            elif event.key == pygame.K_DOWN:
                updated_height = max(8, height - 2)
                if updated_height != height:
                    height = updated_height
                    regenerate_dimensions()
            elif event.key == pygame.K_UP:
                updated_height = min(30, height + 2)
                if updated_height != height:
                    height = updated_height
                    regenerate_dimensions()
            elif pygame.key.name(event.key) in ("+", "="):
                zoom = min(3.0, round(zoom + 0.25, 2))
                clamp_pan()
            elif pygame.key.name(event.key) == "-":
                zoom = max(0.5, round(zoom - 0.25, 2))
                clamp_pan()
            elif event.key == pygame.K_c:
                show_coordinates = not show_coordinates
                status = (
                    "Coordonnees affichees." if show_coordinates
                    else "Coordonnees masquees."
                )
            elif event.key == pygame.K_a:
                algorithm = "prim" if algorithm == "dfs" else "dfs"
                grid, solution = generate_preview()
                pan = (0, 0)
                update_comparison()
                status = f"Algorithme: {algorithm.upper()}."
            elif event.key == pygame.K_v:
                comparing = not comparing
                update_comparison()
                status = (
                    "Comparaison activee." if comparing
                    else "Comparaison masquee."
                )
            elif event.key == pygame.K_SPACE:
                show_solution = not show_solution
                status = (
                    "Solution affichee." if show_solution
                    else "Solution masquee."
                )
            elif event.key == pygame.K_o:
                mark_rooms = not mark_rooms
                status = (
                    "Outil salle: clique les cellules a marquer."
                    if mark_rooms else "Outil salle desactive."
                )
            elif event.key in (pygame.K_g, pygame.K_RETURN):
                entry = (0, 0)
                exit_ = (width - 1, height - 1)
                grid, solution = generate_preview()
                room_cells = {
                    point for point in room_cells
                    if point[0] < width and point[1] < height
                }
                pan = (0, 0)
                update_comparison()
                status = "Labyrinthe genere avec la seed affichee."
            elif event.key == pygame.K_r:
                seed = random.SystemRandom().randrange(0, 2**31)
                seed_text = str(seed)
                entry = (0, 0)
                exit_ = (width - 1, height - 1)
                grid, solution = generate_preview()
                pan = (0, 0)
                update_comparison()
                status = "Nouvelle seed aleatoire."
            elif event.key == pygame.K_s:
                try:
                    target = Path.cwd() / "generated_maze.txt"
                    export_maze(str(target), grid, entry, exit_)
                    status = "Export: generated_maze.txt"
                except (OSError, ValueError) as error:
                    print(f"Could not export maze: {error}", file=sys.stderr)
                    status = "Echec export: verifier la console."
            elif event.key == pygame.K_b:
                try:
                    target = Path.cwd() / "generated_maze.rooms.txt"
                    target.write_text(
                        format_room_markers(room_cells), encoding="utf-8"
                    )
                    status = "Salles exportees: generated_maze.rooms.txt"
                except OSError as error:
                    print(f"Could not export room markers: {error}",
                          file=sys.stderr)
                    status = "Echec export des salles: voir la console."
