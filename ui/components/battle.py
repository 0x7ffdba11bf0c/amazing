"""Reusable battle rendering components."""

from __future__ import annotations

from typing import Any, Optional
from ui.components.surfaces import SurfaceComponents
from ui.runtime import pygame
from ui.sprite_assets import (
    BOMB,
    BOSS_BAT,
    COIN,
    DARK_BUTTON,
    DARK_PROGRESS_TRACK,
    POTION,
    RING,
    STAIRS_UP,
    SWORD,
    WALL_TORCH,
    SpriteSpec,
    floor_sprite,
    monster_sprite,
    player_sprite,
    wall_sprite,
)
from ui.themes import OVERLAYS, PALETTE, UI_TOKENS, VISUAL_EFFECTS
import math


class BattleComponents(SurfaceComponents):
    @staticmethod
    def draw_combat_seal(
            screen: Any, center_x: int, floor_y: int,
            diameter: int, accent: tuple[int, int, int]) -> None:
        """Give each combatant a subdued, engraved arena sigil."""
        width = max(72, diameter)
        height = max(16, width // 5)
        seal = pygame.Rect(
            center_x - width // 2, floor_y - height // 2,
            width, height
        )
        pygame.draw.ellipse(screen, PALETTE["shadow"], seal.inflate(12, 4))
        pygame.draw.ellipse(screen, PALETTE["stone_light"], seal, 1)
        inner = seal.inflate(-12, -4)
        if inner.width > 0 and inner.height > 0:
            pygame.draw.ellipse(screen, accent, inner, 1)
        for index in range(8):
            angle = math.tau * index / 8
            start = (
                center_x + int(math.cos(angle) * width * 0.39),
                floor_y + int(math.sin(angle) * height * 0.31),
            )
            end = (
                center_x + int(math.cos(angle) * width * 0.48),
                floor_y + int(math.sin(angle) * height * 0.43),
            )
            pygame.draw.line(screen, accent, start, end, 1)

    def draw_health_bar(self, screen: Any, rect: Any, value: int,
                        maximum: int, color: tuple[int, int, int]) -> None:
        screen.blit(
            self.sprites.scaled(DARK_PROGRESS_TRACK, rect.size), rect.topleft
        )
        fill = rect.inflate(-4, -4)
        if maximum > 0 and fill.width > 0 and fill.height > 0:
            fill.width = max(
                0, min(fill.width, fill.width * value // maximum)
            )
            if fill.width:
                pygame.draw.rect(screen, color, fill)
                highlight = tuple(
                    min(
                        255, channel + VISUAL_EFFECTS["bar_highlight"]
                    )
                    for channel in color
                )
                pygame.draw.line(
                    screen, highlight, (fill.x + 4, fill.y + 2),
                    (max(fill.x + 4, fill.right - 4), fill.y + 2), 1
                )

    def draw_experience_bar(
            self, screen: Any, rect: Any, value: int, maximum: int) -> None:
        """Draw XP with a restrained, desaturated magical-blue fill."""
        screen.blit(
            self.sprites.scaled(DARK_PROGRESS_TRACK, rect.size), rect.topleft
        )
        if maximum <= 0 or rect.width <= 6 or rect.height <= 6:
            return
        fill_width = (
            (rect.width - 6) * max(0, min(value, maximum)) // maximum
        )
        if fill_width:
            fill = pygame.Rect(
                rect.x + 3, rect.y + 3, fill_width, rect.height - 6
            )
            xp_color = PALETTE["mystic"]
            pygame.draw.rect(screen, xp_color, fill)
            pygame.draw.line(
                screen,
                tuple(
                    min(
                        255, channel + VISUAL_EFFECTS["bar_highlight"]
                    )
                    for channel in xp_color
                ),
                (fill.x + 1, fill.y + 1),
                (max(fill.x + 1, fill.right - 2), fill.y + 1),
                1,
            )

    def draw_progress_card(
            self, screen: Any, position: tuple[int, int], health: int,
            max_health: int, xp_label: str, experience: int,
            next_level_xp: int, credits: int) -> None:
        """Draw the hero portrait beside health, XP and credit indicators."""
        x, y = position
        portrait = pygame.Rect(x, y, 56, 80)
        pygame.draw.rect(
            screen, PALETTE["charcoal"], portrait, border_radius=5
        )
        pygame.draw.rect(
            screen, PALETTE["bronze"], portrait, 1, border_radius=5
        )
        self.blit_sprite(
            screen, player_sprite(self.player_class_key), portrait.center,
            68, animate=False
        )

        details_x = portrait.right + 8
        details_width = 180 - (details_x - x)
        self.text(
            screen, f"PV  {max(0, health)}/{max_health}",
            (details_x, y + 1), 9, PALETTE["ivory"], True
        )
        self.draw_health_bar(
            screen,
            pygame.Rect(details_x, y + 15, details_width, 13),
            health, max_health, PALETTE["blood"]
        )
        self.text(
            screen, xp_label[:24], (details_x, y + 32), 8,
            PALETTE["gold"], True
        )
        self.draw_experience_bar(
            screen,
            pygame.Rect(details_x, y + 45, details_width, 12),
            experience, next_level_xp
        )
        self.sprites.draw(
            screen, COIN, (details_x + 7, y + 72), (14, 14)
        )
        self.text(
            screen, f"{credits} CREDITS",
            (details_x + 18, y + 67), 9, PALETTE["gold"], True
        )

    def draw_battle_status_panel(
            self, screen: Any, panel: Any, player_health: int,
            player_max_health: int, energy: int, max_energy: int,
            potions: int, bombs: int, credits: int, armor: int,
            weapon_damage: int, armor_trait: str, weapon_trait: str,
            player_affinity: str, player_statuses: tuple[str, ...],
            event_log: list[str], compact: bool) -> None:
        self.draw_panel(screen, panel, "battle")
        if compact:
            self.text(
                screen, "HÉROS", (panel.x + 12, panel.y + 8),
                11, PALETTE["gold"], True, True
            )
            self.text(
                screen,
                f"{max(0, player_health)} / {player_max_health} PV",
                (panel.right - 116, panel.y + 8), 9,
                PALETTE["ivory"], True
            )
            self.draw_health_bar(
                screen,
                pygame.Rect(panel.x + 12, panel.y + 24,
                            panel.width - 24, 10),
                player_health, player_max_health, PALETTE["moss"]
            )
            self.text(
                screen, f"ENERGIE  {energy}/{max_energy}",
                (panel.x + 12, panel.y + 39), 8,
                PALETTE["ivory"], True
            )
            self.text(
                screen, "+2 / TOUR",
                (panel.right - 72, panel.y + 39), 7,
                PALETTE["muted"], True
            )
            self.draw_health_bar(
                screen,
                pygame.Rect(panel.x + 12, panel.y + 51,
                            panel.width - 24, 8),
                energy, max_energy, PALETTE["mystic"]
            )
            self.text(
                screen,
                f"POTIONS x{potions}   BOMBES x{bombs}   "
                f"{credits} CREDITS",
                (panel.x + 12, panel.y + 62), 8, PALETTE["ivory"], True
            )
            self.text(
                screen,
                f"ARMURE -{armor}   ARME +{weapon_damage}",
                (panel.x + 12, panel.y + 75), 8, PALETTE["bronze"], True
            )
            traits = "  ".join(
                trait for trait in (armor_trait, weapon_trait) if trait
            )
            player_state = "  ".join(
                value for value in (
                    traits,
                    f"AFFINITE {player_affinity.upper()}"
                    if player_affinity else "",
                    ", ".join(player_statuses),
                ) if value
            )
            if player_state:
                self.text(
                    screen, player_state[:54],
                    (panel.x + 12, panel.y + 89), 7, PALETTE["gold"]
                )
            return

        y = panel.y
        self.text(
            screen, "HÉROS", (panel.x + 16, y + 12),
            14, PALETTE["gold"], True, True
        )
        self.text(
            screen, "JOUEUR", (panel.right - 66, y + 16),
            8, PALETTE["muted"], True
        )
        self.text(
            screen, "PV", (panel.x + 16, y + 39),
            10, PALETTE["muted"], True
        )
        self.text(
            screen, f"{max(0, player_health)} / {player_max_health} PV",
            (panel.right - 104, y + 37), 11,
            PALETTE["ivory"], True
        )
        self.draw_health_bar(
            screen,
            pygame.Rect(panel.x + 16, y + 54, panel.width - 32, 13),
            player_health, player_max_health, PALETTE["moss"]
        )
        self.text(
            screen, f"ENERGIE  {energy}/{max_energy}",
            (panel.x + 16, y + 75), 9, PALETTE["ivory"], True
        )
        self.text(
            screen, "+2 / TOUR", (panel.right - 82, y + 75),
            8, PALETTE["muted"], True
        )
        self.draw_health_bar(
            screen,
            pygame.Rect(panel.x + 16, y + 91, panel.width - 32, 9),
            energy, max_energy, PALETTE["mystic"]
        )
        self.sprites.draw(
            screen, POTION, (panel.x + 21, y + 116), (14, 14)
        )
        self.text(
            screen, f"POTIONS x{potions}",
            (panel.x + 32, y + 111), 9, PALETTE["ivory"], True
        )
        self.sprites.draw(
            screen, BOMB, (panel.x + 153, y + 116), (14, 14)
        )
        self.text(
            screen, f"BOMBES x{bombs}",
            (panel.x + 164, y + 111), 9, PALETTE["ivory"], True
        )
        self.sprites.draw(
            screen, COIN, (panel.x + 21, y + 138), (14, 14)
        )
        self.text(
            screen, f"{credits} CREDITS",
            (panel.x + 32, y + 133), 9, PALETTE["gold"], True
        )
        self.text(
            screen, f"ARMURE -{armor}  ARME +{weapon_damage}",
            (panel.x + 16, y + 151), 9, PALETTE["bronze"], True
        )
        traits = "  ".join(
            trait for trait in (armor_trait, weapon_trait) if trait
        )
        if traits:
            self.text(
                screen, traits[:34], (panel.x + 16, y + 167),
                8, PALETTE["gold"], True
            )
        player_state = "  ".join(
            value for value in (
                f"AFFINITE {player_affinity.upper()}"
                if player_affinity else "",
                f"ETATS {', '.join(player_statuses)}"
                if player_statuses else "",
            ) if value
        )
        if player_state:
            self.text(
                screen, player_state[:48], (panel.x + 16, y + 178),
                8, PALETTE["ivory"], True
            )
        latest_event = event_log[-1] if event_log else "Le combat commence."
        latest_event_width = max(18, (panel.width - 32) // 6)
        pygame.draw.line(
            screen, PALETTE["stone_light"],
            (panel.x + 14, y + 185), (panel.right - 14, y + 185), 1
        )
        self.text(
            screen, latest_event[:latest_event_width],
            (panel.x + 16, y + 192), 9, PALETTE["ivory"]
        )

    def draw_battle_scene(
            self, screen: Any, enemy_name: str, enemy_health: int,
            enemy_max_health: int, player_health: int,
            player_max_health: int, potions: int, bombs: int, credits: int,
            commands: list[str], disabled_commands: set[int],
            last_action: Optional[int], is_boss: bool,
            event_log: list[str], energy: int = 10,
            max_energy: int = 10,
            command_title: str = "COMMANDES", armor: int = 0,
            weapon_damage: int = 0,
            enemy_intent: str = "", armor_trait: str = "",
            weapon_trait: str = "",
            enemy_sprite: Optional[SpriteSpec] = None,
            command_details: Optional[dict[int, str]] = None,
            command_subtitles: Optional[dict[int, str]] = None,
            command_icons: Optional[dict[int, SpriteSpec]] = None,
            player_affinity: str = "",
            enemy_affinity: str = "",
            player_statuses: tuple[str, ...] = (),
            enemy_statuses: tuple[str, ...] = (),
            player_damage_popup: str = "",
            enemy_damage_popup: str = "") -> list[Any]:
        """Render a turn-based RPG battle field, status windows and menu."""
        if pygame is None:
            return []

        width, height = screen.get_size()
        big_action_grid = len(commands) == 4
        margin = 28
        gap = 12
        if big_action_grid:
            bottom_y = height // 2
            bottom_height = height - bottom_y - 28
        else:
            bottom_height = 220
            bottom_y = height - bottom_height - 28
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill(OVERLAYS["veil"])
        screen.blit(veil, (0, 0))

        title = "DUEL DE BOSS" if is_boss else "COMBAT"
        header = pygame.Rect(28, 16, width - 56, 50)
        self.draw_panel(screen, header, "battle")
        accent = PALETTE["blood"] if is_boss else PALETTE["bronze"]
        pygame.draw.rect(
            screen, accent, pygame.Rect(header.x + 10, header.y + 9, 3, 32),
            border_radius=2
        )
        self.text(
            screen, title, (header.x + 22, header.y + 6), 19,
            PALETTE["ivory"], True, True
        )
        self.text(
            screen,
            "MENACE MAJEURE" if is_boss else "COMBAT AU TOUR PAR TOUR",
            (header.x + 23, header.y + 30), 8, PALETTE["muted"], True
        )
        self.text(
            screen, "CLIQUEZ POUR CHOISIR",
            (header.right - 220, header.y + 18), 9, PALETTE["gold"], True
        )

        arena = pygame.Rect(
            margin, 78, width - margin * 2, bottom_y - 100
        )
        floor_texture = self.grade_texture(self.sprites.tiled(
            floor_sprite(self.biome_key, 2), (arena.width, arena.height),
            tile_size=(32, 32)
        ), self.biome_key)
        screen.blit(floor_texture, arena.topleft)
        back_wall_height = max(1, arena.height // 2)
        back_wall = self.grade_texture(self.sprites.tiled(
            wall_sprite(self.biome_key),
            (arena.width, back_wall_height),
            pygame.time.get_ticks() // 300,
            tile_size=(32, 64)
        ), self.biome_key)
        screen.blit(back_wall, arena.topleft)
        arena_shade = pygame.Surface(
            (arena.width, arena.height), pygame.SRCALPHA
        )
        arena_shade.fill(OVERLAYS["arena_shade"])
        screen.blit(arena_shade, arena.topleft)
        self.draw_vignette(
            screen, arena, VISUAL_EFFECTS["vignette_alpha"]
        )
        self.draw_ambient(screen, 1 / 60, arena)
        torch_size = self.sprites.fitted_size(WALL_TORCH, 42)
        for torch_x in (arena.left + 54, arena.right - 54):
            self.sprites.draw(
                screen, WALL_TORCH, (torch_x, arena.top + 44), torch_size,
                pygame.time.get_ticks() // 150
            )
        pygame.draw.rect(
            screen, PALETTE["bronze"] if not is_boss else PALETTE["blood"],
            arena, 2
        )
        arena_inner = arena.inflate(-18, -18)
        pygame.draw.rect(
            screen, PALETTE["stone_light"], arena_inner,
            UI_TOKENS.border_thin
        )
        floor_y = arena.bottom - 18
        horizon_y = arena.top + back_wall_height
        pygame.draw.line(
            screen, PALETTE["muted"],
            (arena.left + 2, horizon_y), (arena.right - 2, horizon_y), 2
        )
        pulse = math.sin(pygame.time.get_ticks() / 460) * 4
        enemy_spec = enemy_sprite or (
            BOSS_BAT if is_boss else monster_sprite(
                enemy_name, self.biome_key
            )
        )
        enemy_max_size = 204 if is_boss else 168
        enemy_size = self.sprites.fitted_size(
            enemy_spec, enemy_max_size
        )
        enemy_center = (
            arena.left + int(arena.width * 0.74),
            floor_y - enemy_size[1] // 2 + int(pulse / 2),
        )
        enemy_glow_color = (
            PALETTE["blood"] if is_boss else PALETTE["mystic"]
        )
        enemy_glow_size = max(68, min(132, enemy_size[0]))
        enemy_glow = pygame.Surface(
            (enemy_glow_size * 2, enemy_glow_size * 2), pygame.SRCALPHA
        )
        pygame.draw.circle(
            enemy_glow,
            (
                *enemy_glow_color,
                VISUAL_EFFECTS["boss_glow_alpha"] if is_boss else
                VISUAL_EFFECTS["monster_glow_alpha"]
            ),
            (enemy_glow_size, enemy_glow_size), enemy_glow_size - 8
        )
        pygame.draw.circle(
            enemy_glow,
            (*enemy_glow_color, VISUAL_EFFECTS["glow_outline_alpha"]),
            (enemy_glow_size, enemy_glow_size), enemy_glow_size - 8, 2
        )
        screen.blit(
            enemy_glow,
            (enemy_center[0] - enemy_glow_size,
             enemy_center[1] - enemy_glow_size)
        )
        self.draw_combat_seal(
            screen, enemy_center[0], floor_y,
            max(120, enemy_size[0] + 30), enemy_glow_color
        )
        self.blit_sprite(
            screen, enemy_spec, enemy_center, enemy_max_size
        )
        player_spec = player_sprite(self.player_class_key)
        player_max_size = 102
        player_size = self.sprites.fitted_size(player_spec, player_max_size)
        player_center = (
            arena.left + int(arena.width * 0.27),
            floor_y - player_size[1] // 2,
        )
        self.draw_combat_seal(
            screen, player_center[0], floor_y,
            max(96, player_size[0] + 26), PALETTE["bronze"]
        )
        self.blit_sprite(screen, player_spec, player_center, player_max_size)
        for popup_text, popup_center, popup_color in (
                (player_damage_popup, player_center, PALETTE["cold"]),
                (enemy_damage_popup, enemy_center, PALETTE["blood"])):
            if not popup_text:
                continue
            popup = pygame.Rect(
                popup_center[0] - 48, popup_center[1] - 76, 96, 28
            )
            pygame.draw.rect(
                screen, PALETTE["charcoal"], popup,
                border_radius=UI_TOKENS.radius_lg
            )
            pygame.draw.rect(
                screen, popup_color, popup, UI_TOKENS.border_strong,
                border_radius=UI_TOKENS.radius_lg
            )
            self.text(
                screen, popup_text[:15],
                (popup.centerx, popup.centery), 12, PALETTE["ivory"],
                True, True
            )

        enemy_panel_width = min(350, width // 2 - 28)
        enemy_panel_height = 128 if big_action_grid else 150
        enemy_panel = pygame.Rect(
            arena.right - enemy_panel_width - 16, arena.y + 6,
            enemy_panel_width, enemy_panel_height
        )
        self.draw_panel(screen, enemy_panel, "battle")
        pygame.draw.rect(
            screen, accent,
            pygame.Rect(
                enemy_panel.x + 12, enemy_panel.y + 8, 3,
                24 if big_action_grid else 25
            ),
            border_radius=2
        )
        self.text(
            screen, "BOSS" if is_boss else "ENNEMI",
            (enemy_panel.x + 23, enemy_panel.y + 8), 9,
            PALETTE["gold"], True
        )
        self.text(
            screen, enemy_name[:25],
            (enemy_panel.x + 23, enemy_panel.y + 22),
            14 if big_action_grid else 17,
            PALETTE["ivory"], True, True
        )
        self.text(
            screen, f"PV  {max(0, enemy_health)} / {enemy_max_health}",
            (enemy_panel.x + 16,
             enemy_panel.y + (42 if big_action_grid else 57)),
            9 if big_action_grid else 10,
            PALETTE["muted"], True
        )
        self.draw_health_bar(
            screen,
            pygame.Rect(
                enemy_panel.x + 16,
                enemy_panel.y + (55 if big_action_grid else 75),
                enemy_panel.width - 32,
                10 if big_action_grid else 13
            ),
            enemy_health, enemy_max_health, PALETTE["blood"]
        )
        if enemy_intent:
            intent_rect = pygame.Rect(
                enemy_panel.x + 13,
                enemy_panel.y + (69 if big_action_grid else 98),
                enemy_panel.width - 26,
                19 if big_action_grid else 25
            )
            pygame.draw.rect(
                screen, PALETTE["wine"], intent_rect,
                border_radius=UI_TOKENS.radius_lg
            )
            pygame.draw.rect(
                screen, PALETTE["blood"], intent_rect,
                UI_TOKENS.border_thin,
                border_radius=UI_TOKENS.radius_lg
            )
            self.text(
                screen, f"INTENTION  {enemy_intent[:23]}",
                (enemy_panel.x + 21,
                 enemy_panel.y + (74 if big_action_grid else 105)),
                8 if big_action_grid else 9,
                PALETTE["ivory"], True
            )
        enemy_state = "  ".join(
            value for value in (
                f"AFFINITE {enemy_affinity.upper()}"
                if enemy_affinity else "",
                ", ".join(enemy_statuses),
            ) if value
        )
        if enemy_state:
            self.text(
                screen, enemy_state[:48],
                (enemy_panel.x + 16,
                 enemy_panel.y + (91 if big_action_grid else 126)),
                7 if big_action_grid else 8,
                PALETTE["ivory"], True
            )

        if big_action_grid:
            status_width = min(360, (width - margin * 2 - gap) // 2)
            status_height = min(128, max(88, int(height * 0.18)))
            hero_panel = pygame.Rect(
                arena.x + 16, arena.y + 6, status_width, status_height
            )
            self.draw_battle_status_panel(
                screen, hero_panel, player_health, player_max_health,
                energy, max_energy, potions, bombs, credits, armor,
                weapon_damage, armor_trait, weapon_trait, player_affinity,
                player_statuses, event_log, True
            )
            command_panel = pygame.Rect(
                margin, bottom_y, width - margin * 2, bottom_height
            )
            self.draw_panel(screen, command_panel, "battle")
        else:
            usable_width = width - margin * 2 - gap
            status_width = min(360, int(usable_width * 0.44))
            command_width = usable_width - status_width
            status_panel = pygame.Rect(
                margin, bottom_y, status_width, bottom_height
            )
            command_panel = pygame.Rect(
                status_panel.right + gap, bottom_y,
                command_width, bottom_height
            )
            self.draw_battle_status_panel(
                screen, status_panel, player_health, player_max_health,
                energy, max_energy, potions, bombs, credits, armor,
                weapon_damage, armor_trait, weapon_trait, player_affinity,
                player_statuses, event_log, False
            )
            self.draw_panel(screen, command_panel, "battle")
        self.text(
            screen, command_title,
            (command_panel.x + 16, bottom_y + 12),
            14 if big_action_grid else 12,
            PALETTE["gold"], True, True
        )
        self.text(
            screen,
            "CLIQUEZ SUR UNE ACTION" if big_action_grid
            else "CHOISISSEZ VOTRE ACTION",
            (command_panel.right - 196, bottom_y + 16),
            9 if big_action_grid else 8,
            PALETTE["muted"], True
        )
        command_buttons = []
        mouse = pygame.mouse.get_pos()
        grid_menu = len(commands) > 5
        if big_action_grid:
            top_padding = min(
                40, max(22, command_panel.height // 8)
            )
            footer_padding = min(
                30, max(20, command_panel.height // 8)
            )
            row_gap = min(
                12, max(8, command_panel.height // 20)
            )
            button_height = min(
                150,
                max(
                    36,
                    (
                        command_panel.height - top_padding
                        - footer_padding - row_gap
                    ) // 2
                )
            )
            row_step = button_height + row_gap
            first_row_y = bottom_y + top_padding
            row_width = (command_panel.width - 44) // 2
        else:
            button_height = (
                29 if grid_menu else 26 if len(commands) > 4 else 30
            )
            row_step = (
                35 if grid_menu else 29 if len(commands) > 4 else 34
            )
            first_row_y = bottom_y + 39
            row_width = (
                (command_panel.width - 36) // 2
                if grid_menu else command_panel.width - 24
            )
        hovered_command: Optional[str] = None
        hovered_index: Optional[int] = None
        selected_action = last_action if not big_action_grid else None
        if big_action_grid:
            selected_action = (
                {
                    1: 1, 2: 2, 3: 4, 4: 2,
                    5: 4, 6: 3, 7: 4,
                }.get(last_action)
                if last_action is not None else None
            )
        if (selected_action is not None
                and (selected_action in disabled_commands
                     or not 1 <= selected_action <= len(commands))):
            selected_action = None
        if not big_action_grid and selected_action is None:
            selected_action = next(
                (index + 1 for index in range(len(commands))
                 if index + 1 not in disabled_commands),
                None
            )
        for index, command in enumerate(commands):
            column = index % 2 if big_action_grid or grid_menu else 0
            row_index = index // 2 if big_action_grid or grid_menu else index
            row_y = first_row_y + row_index * row_step
            row = pygame.Rect(
                command_panel.x + (
                    16 if big_action_grid else 12
                ) + column * (row_width + 12),
                row_y, row_width, button_height
            )
            command_buttons.append(row)
            disabled = index + 1 in disabled_commands
            over = row.collidepoint(mouse)
            hovered = over and not disabled
            selected = selected_action == index + 1
            if over:
                hovered_command = command
                hovered_index = index + 1
            accent_colors = (
                PALETTE["blood"], PALETTE["moss"],
                PALETTE["mystic"], PALETTE["bronze"],
            )
            action_accent = accent_colors[index % len(accent_colors)]
            fill = (
                PALETTE["disabled"] if disabled else
                PALETTE["leather"] if selected else
                PALETTE["stone"] if hovered else
                PALETTE["charcoal"]
            )
            border = (
                PALETTE["muted"] if disabled else
                PALETTE["ivory"] if selected else
                PALETTE["gold"] if hovered else
                PALETTE["bronze"]
            )
            pygame.draw.rect(screen, PALETTE["shadow"], row.move(2, 3))
            if big_action_grid:
                self.draw_asset_frame(screen, row, DARK_BUTTON, 5)
                inner = row.inflate(-10, -10)
                pygame.draw.rect(screen, fill, inner)
                pygame.draw.rect(
                    screen, border, inner,
                    UI_TOKENS.border_strong if hovered or selected
                    else UI_TOKENS.border_thin
                )
            else:
                pygame.draw.rect(screen, fill, row)
                pygame.draw.rect(
                    screen, border,
                    row, UI_TOKENS.border_strong if hovered or selected
                    else UI_TOKENS.border_thin
                )
            pygame.draw.rect(
                screen, action_accent if not disabled else PALETTE["muted"],
                pygame.Rect(
                    row.x + (5 if big_action_grid else 0),
                    row.y + (5 if big_action_grid else 0), 3,
                    row.height - (10 if big_action_grid else 0)
                )
            )
            if hovered or selected:
                pygame.draw.line(
                    screen, action_accent, (row.x + 7, row.y + 7),
                    (row.x + 25, row.y + 7), 2
                )
            normalized_command = command.upper()
            icon = (
                command_icons.get(index + 1)
                if command_icons and index + 1 in command_icons else
                POTION if "POTION" in normalized_command else
                POTION if "OBJET" in normalized_command
                or "SAC" in normalized_command else
                BOMB if "BOMBE" in normalized_command else
                SWORD if "ATTAQU" in normalized_command
                or "FRAPPE" in normalized_command else
                STAIRS_UP if "FUIR" in normalized_command else
                RING if "DEFI" in normalized_command
                or "REPOS" in normalized_command
                or "TALENT" in normalized_command else
                STAIRS_UP if "TACTIQUE" in normalized_command else
                STAIRS_UP if "RETOUR" in normalized_command else
                None
            )
            if icon is not None:
                icon_x = row.x + (48 if big_action_grid else 20)
                self.sprites.draw(
                    screen, icon, (icon_x, row.centery),
                    (38, 38) if big_action_grid else (18, 18)
                )
            label_x = row.x + (
                82 if big_action_grid and icon is not None else
                24 if big_action_grid else
                44 if icon is not None else 12
            )
            label_color = (
                PALETTE["muted"] if disabled else PALETTE["ivory"]
            )
            if big_action_grid:
                self.text(
                    screen, command,
                    (label_x, row.centery - 19), 20, label_color,
                    hovered or selected, True
                )
                subtitle = (
                    command_subtitles.get(index + 1, "")
                    if command_subtitles else ""
                )
                if subtitle:
                    self.text(
                        screen, subtitle[:23],
                        (label_x, row.centery + 8), 11, PALETTE["muted"]
                    )
            else:
                self.text(
                    screen, command,
                    (label_x, row.y + 5), 11, label_color,
                    hovered or selected
                )
        hint = (
            "CLIQUEZ SUR UNE ACTION"
            if big_action_grid else
            "CLIQUEZ POUR CHOISIR"
        )
        detail_index = hovered_index or selected_action
        if command_details and detail_index in command_details:
            hint = command_details[detail_index]
        elif hovered_command:
            command = hovered_command.upper()
            if "POTION" in command:
                hint = f"Rend jusqu'a 3 PV  |  stock : {potions}"
            elif "BOMBE" in command:
                hint = f"Inflige 4 degats  |  stock : {bombs}"
            elif "FUIR" in command:
                hint = "55% de chance de s'echapper"
            elif "DEFI" in command:
                hint = "Coute 2 credits  |  degats variables"
            elif "REPOS" in command:
                hint = "Recupere 4 points d'energie"
            elif "ATTAQUER" in command:
                hint = "Choisissez une technique et son cout en energie"
        self.text(
            screen, hint[:max(20, (command_panel.width - 32) // 5)],
            (command_panel.x + 16,
             command_panel.bottom - 20 if big_action_grid
             else bottom_y + 195),
            9, PALETTE["muted"], True
        )
        return command_buttons
