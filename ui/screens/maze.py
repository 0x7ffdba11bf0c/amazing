"""Graphical dungeon map and fog-of-war rendering."""

from __future__ import annotations

from game_ui import PALETTE, THEME_ACCENTS
from ui.application import GAME_UI, pygame
from ui.screens.common import draw_text
from ui.screens.terminal import LEVEL_THEMES
from typing import Any, Optional
from dungeon.events import EventReward
from dungeon.generator import DungeonOverlay
from maze_generator import MazeGenerator, Grid, Cell
from gameplay.progression import MAX_CHARACTER_LEVEL, experience_to_next_level
from ui.sprite_assets import (
    ALTAR,
    BOMB,
    CHEST_CLOSED,
    CHEST_IRON,
    COIN,
    KEY,
    POTION,
    STAIRS_DOWN,
    STAIRS_UP,
    SWORD,
)


def reveal_nearby(position: Cell, width: int, height: int,
                  discovered: set[Cell], radius: int = 3) -> None:
    """Reveal a circular patch around the player for the fog-of-war map."""
    px, py = position
    for y in range(max(0, py - radius), min(height, py + radius + 1)):
        for x in range(max(0, px - radius), min(width, px + radius + 1)):
            if (x - px) ** 2 + (y - py) ** 2 <= radius ** 2:
                discovered.add((x, y))


def reveal_event_map(
        grid: Grid, position: Cell, exit_: Cell, discovered: set[Cell],
        reward: EventReward
        ) -> Optional[str]:
    """Apply map knowledge granted by an accepted event."""
    if reward.reveal_path:
        path = MazeGenerator.shortest_path(grid, position, exit_)
        if not path:
            raise ValueError("The boss path cannot be revealed")
        discovered.update(path)
        return "Chemin vers le boss revele."
    if reward.reveal_area:
        reveal_nearby(
            position, len(grid[0]), len(grid), discovered, radius=5
        )
        return "Secteur voisin revele."
    return None


def draw_graphical_maze(screen: Any, grid: Grid, entry: Cell,
                        exit_: Cell, player: Cell, monsters: set[Cell],
                        treasures: set[Cell], level: int,
                        health: int, max_health: int, potions: int,
                        bombs: int, credits: int, score: int = 0,
                        best_score: int = 0,
                        high_contrast: bool = False,
                        event_log: Optional[list[str]] = None,
                        discovered: Optional[set[Cell]] = None,
                        elapsed_seconds: int = 0,
                        solution: Optional[list[Cell]] = None,
                        armor: int = 0, weapon_damage: int = 0,
                        armor_name: str = "AUCUNE",
                        weapon_name: str = "AUCUNE",
                        dungeon_overlay: Optional[DungeonOverlay] = None,
                        character_level: Optional[int] = None,
                        experience: Optional[int] = None,
                        monster_sprite_origins: Optional[
                            dict[Cell, Cell]
                        ] = None
                        ) -> None:
    """Render the textured dungeon, fog map, player status and journal."""
    if pygame is None:
        return

    if character_level is not None:
        GAME_UI.character_level = character_level
    if experience is not None:
        GAME_UI.experience = experience
    shown_character_level = GAME_UI.character_level
    shown_experience = GAME_UI.experience

    width, height = screen.get_size()
    board_width = width - 260
    margin = 28
    cell_size = max(
        8,
        min((board_width - 2 * margin) // len(grid[0]),
            (height - 116) // len(grid))
    )
    board_x = margin
    board_y = max(94, (height - cell_size * len(grid)) // 2)

    theme_index = (level - 1) % len(LEVEL_THEMES)
    if dungeon_overlay is not None:
        GAME_UI.biome_key = dungeon_overlay.biome.key
    biome_key = GAME_UI.biome_key
    biome_accent = (
        PALETTE[dungeon_overlay.biome.accent]
        if dungeon_overlay is not None else THEME_ACCENTS[theme_index]
    )
    accent = PALETTE["ivory"] if high_contrast else biome_accent
    screen.fill(PALETTE["void"])
    GAME_UI.draw_ambient(screen, 1 / 60)
    draw_text(screen, "A-MAZE-ING", (margin, 24), 21,
              PALETTE["ivory"], True, True)
    draw_text(screen, "ROGUELITE INFINI", (margin, 50), 13,
              accent, True, True)

    board_rect = pygame.Rect(
        board_x - 12, board_y - 12,
        cell_size * len(grid[0]) + 24, cell_size * len(grid) + 24
    )
    GAME_UI.draw_panel(screen, board_rect, "stone")

    GAME_UI.draw_maze_board(
        screen, grid, (board_x, board_y), cell_size, theme_index,
        discovered, MazeGenerator.N, MazeGenerator.W,
        MazeGenerator.E, MazeGenerator.S, biome_key
    )

    def center(point: Cell) -> tuple[int, int]:
        x, y = point
        return (board_x + x * cell_size + cell_size // 2,
                board_y + y * cell_size + cell_size // 2)

    if solution:
        solution_points = [center(point) for point in solution]
        if len(solution_points) > 1:
            pygame.draw.lines(
                screen, PALETTE["gold"], False, solution_points,
                max(2, cell_size // 7)
            )

    if discovered is None or entry in discovered:
        GAME_UI.blit_sprite(
            screen, STAIRS_UP, center(entry), max(8, cell_size - 2)
        )
    if discovered is None or exit_ in discovered:
        GAME_UI.blit_sprite(
            screen, STAIRS_DOWN, center(exit_), max(8, cell_size - 2)
        )

    for point in monsters:
        if discovered is not None and point not in discovered:
            continue
        sprite_origin = (
            monster_sprite_origins.get(point, point)
            if monster_sprite_origins is not None else point
        )
        GAME_UI.draw_map_monster_sprite(
            screen, center(point), max(8, cell_size - 2),
            biome_key, sprite_origin[0], sprite_origin[1]
        )

    for point in treasures:
        if discovered is not None and point not in discovered:
            continue
        GAME_UI.blit_sprite(
            screen,
            CHEST_IRON if sum(point) % 3 == 0 else CHEST_CLOSED,
            center(point), max(8, cell_size - 2)
        )

    if dungeon_overlay is not None:
        room_sprites = {
            "sanctuary": ALTAR,
            "armory": SWORD,
            "observatory": KEY,
        }
        for room in dungeon_overlay.rooms:
            if discovered is not None and room.position not in discovered:
                continue
            GAME_UI.blit_sprite(
                screen, room_sprites[room.kind], center(room.position),
                max(8, cell_size - 2)
            )
        for event in dungeon_overlay.events:
            if discovered is not None and event.position not in discovered:
                continue
            if event.key == "traveler":
                GAME_UI.blit_sprite(
                    screen, COIN, center(event.position),
                    max(8, cell_size - 2)
                )
                continue
            event_sprites = (ALTAR, KEY, POTION, BOMB)
            event_index = sum(ord(char) for char in event.key) % len(
                event_sprites
            )
            GAME_UI.blit_sprite(
                screen, event_sprites[event_index], center(event.position),
                max(8, cell_size - 2)
            )
        px, py = player
        for secret in dungeon_overlay.secrets:
            if (abs(secret[0] - px) + abs(secret[1] - py) <= 1
                    and (discovered is None or secret in discovered)):
                GAME_UI.blit_sprite(
                    screen, ALTAR, center(secret), max(8, cell_size - 2)
                )

    GAME_UI.draw_player_sprite(
        screen, center(player), max(8, cell_size - 2)
    )

    panel_x = board_width + 28
    GAME_UI.draw_panel(
        screen, pygame.Rect(panel_x - 10, 22, 222, height - 44), "stone"
    )

    theme = LEVEL_THEMES[theme_index]
    draw_text(screen, f"ETAGE {level:02d}", (panel_x, 38), 23,
              accent, True, True)
    biome_name = (
        dungeon_overlay.biome.name
        if dungeon_overlay is not None else theme["name"]
    )
    draw_text(screen, biome_name, (panel_x, 70), 13,
              PALETTE["muted"], True, True)
    draw_text(screen, "OBJECTIF: ATTEINDRE LE PORTAIL",
              (panel_x, 96), 9, PALETTE["muted"])

    if shown_character_level < MAX_CHARACTER_LEVEL:
        next_level_xp = experience_to_next_level(shown_character_level)
        xp_label = (
            f"N{shown_character_level}  "
            f"XP {shown_experience}/{next_level_xp}"
        )
        xp_value, xp_maximum = shown_experience, next_level_xp
    else:
        xp_label = f"N{shown_character_level}  MAX"
        xp_value, xp_maximum = 1, 1
    GAME_UI.draw_progress_card(
        screen, (panel_x, 124), health, max_health, xp_label,
        xp_value, xp_maximum, credits
    )

    draw_text(screen, f"POTIONS {potions}   BOMBES {bombs}",
              (panel_x, 224), 10, PALETTE["ivory"], True)
    draw_text(screen, f"ARMURE -{armor}   ARME +{weapon_damage}",
              (panel_x, 246), 10, PALETTE["ivory"], True)

    draw_text(screen, f"SCORE  {score:06d}", (panel_x, 296), 12,
              PALETTE["ivory"], True)
    draw_text(screen, f"RECORD  {best_score:06d}", (panel_x, 317), 10,
              PALETTE["muted"])
    minutes, seconds = divmod(max(0, elapsed_seconds), 60)
    draw_text(screen, f"TEMPS  {minutes:02d}:{seconds:02d}",
              (panel_x, 335), 10, PALETTE["muted"])

    draw_text(screen, "CARTE EXPLOREE", (panel_x, 357), 10,
              PALETTE["gold"], True)
    if not GAME_UI.minimap_expanded:
        GAME_UI.draw_minimap(
            screen, pygame.Rect(panel_x, 374, 180, 64), grid,
            discovered if discovered is not None else {
                (x, y) for y in range(len(grid))
                for x in range(len(grid[0]))
            },
            player, entry, exit_, monsters, treasures,
            MazeGenerator.N, MazeGenerator.E,
            MazeGenerator.S, MazeGenerator.W,
            shops={
                event.position for event in dungeon_overlay.events
                if event.key == "traveler"
            } if dungeon_overlay is not None else set(),
            monster_sprite_origins=monster_sprite_origins
        )
    portal_status = "PORTAIL DECOUVERT" if (
        discovered is None or exit_ in discovered
    ) else "PORTAIL A DECOUVRIR"
    draw_text(screen, portal_status, (panel_x, 446), 10,
              PALETTE["gold"], True)
    draw_text(screen, "FLECHES / WASD: BOUGER", (panel_x, 465), 9,
              PALETTE["ivory"], True)
    draw_text(screen, "TAB: PERSONNAGE & STATS",
              (panel_x, 477), 8, PALETTE["gold"], True)
    draw_text(screen, "I: SAC    H: POTION    C: CONTRASTE",
              (panel_x, 492), 8,
              PALETTE["muted"])
    draw_text(screen, "ESC: PAUSE   MAINTENIR: AVANCER",
              (panel_x, 508), 8, PALETTE["muted"])
    draw_text(screen, "M: AGRANDIR LA CARTE", (panel_x, 530), 9,
              PALETTE["gold"], True)
    draw_text(screen, "!  ENNEMI", (panel_x, 550), 10,
              PALETTE["blood"], True)
    draw_text(screen, "$  TRESOR", (panel_x, 568), 10,
              PALETTE["gold"], True)
    draw_text(screen, "COIN  BOUTIQUE", (panel_x, 586), 9,
              PALETTE["gold"], True)
    pygame.draw.line(screen, PALETTE["bronze"], (panel_x, 604),
                     (panel_x + 180, 604), 1)
    draw_text(screen, "JOURNAL DE RUN", (panel_x, 612), 10,
              PALETTE["gold"], True)
    for index, message in enumerate(reversed((event_log or [])[-4:])):
        draw_text(screen, message[:30], (panel_x, 631 + index * 16), 9,
                  PALETTE["ivory"])

    if GAME_UI.minimap_expanded:
        map_cell_size = max(
            1,
            min((width - 100) // len(grid[0]),
                (height - 160) // len(grid))
        )
        map_width = map_cell_size * len(grid[0])
        map_height = map_cell_size * len(grid)
        map_panel = pygame.Rect(
            (width - map_width - 36) // 2,
            (height - map_height - 68) // 2,
            map_width + 36, map_height + 68
        )
        GAME_UI.draw_panel(screen, map_panel, "stone")
        draw_text(
            screen, "CARTE DU DONJON",
            (map_panel.x + 18, map_panel.y + 12), 17,
            PALETTE["gold"], True, True
        )
        draw_text(
            screen, "M / ECHAP : FERMER",
            (map_panel.right - 158, map_panel.y + 17), 9,
            PALETTE["muted"], True
        )
        GAME_UI.draw_minimap(
            screen,
            pygame.Rect(
                map_panel.x + 18, map_panel.y + 42,
                map_width, map_height
            ),
            grid,
            discovered if discovered is not None else {
                (x, y) for y in range(len(grid))
                for x in range(len(grid[0]))
            },
            player, entry, exit_, monsters, treasures,
            MazeGenerator.N, MazeGenerator.E,
            MazeGenerator.S, MazeGenerator.W,
            shops={
                event.position for event in dungeon_overlay.events
                if event.key == "traveler"
            } if dungeon_overlay is not None else set(),
            monster_sprite_origins=monster_sprite_origins
        )
