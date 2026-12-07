"""Reusable menus rendering components."""

from __future__ import annotations

from gameplay.classes import CharacterClass
from gameplay.run_builds import UpgradeDefinition
from typing import Any
from ui.components.surfaces import SurfaceComponents
from ui.runtime import pygame
from ui.sprite_assets import (
    CAVE_FOG,
    COIN,
    GATEHOUSE,
    POTION,
    RING,
    SWORD,
    WALL_TORCH,
    floor_sprite,
    player_sprite,
    wall_sprite,
)
from ui.themes import (
    OVERLAYS,
    PALETTE,
    RARITY_ACCENTS,
    UI_TOKENS,
    VISUAL_EFFECTS,
)
import textwrap


class MenuComponents(SurfaceComponents):
    def draw_upgrade_choice(
            self, screen: Any, level: int,
            offers: tuple[UpgradeDefinition, ...],
            synergy_hints: dict[str, str],
            upgrade_ranks: dict[str, int]) -> list[Any]:
        """Render three distinct level-up cards and return their hit boxes."""
        width, height = screen.get_size()
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill(OVERLAYS["veil"])
        screen.blit(veil, (0, 0))
        panel = pygame.Rect(
            max(20, (width - 1120) // 2),
            max(24, (height - 540) // 2),
            min(1120, width - 40),
            min(540, height - 48),
        )
        self.draw_panel(screen, panel, "stone")
        self.text(
            screen, f"NIVEAU {level}  |  CHOISISSEZ UN TALENT",
            (panel.centerx, panel.y + 28), 24, PALETTE["gold"], True, True
        )
        self.text(
            screen, "Une seule amelioration sera conservee pour ce run.",
            (panel.centerx, panel.y + 59), 11, PALETTE["muted"],
            False, True
        )
        ornament_y = panel.y + 74
        ornament_half_width = min(130, panel.width // 5)
        pygame.draw.line(
            screen, PALETTE["bronze"],
            (panel.centerx - ornament_half_width, ornament_y),
            (panel.centerx - 12, ornament_y), UI_TOKENS.border_thin
        )
        pygame.draw.line(
            screen, PALETTE["bronze"],
            (panel.centerx + 12, ornament_y),
            (panel.centerx + ornament_half_width, ornament_y),
            UI_TOKENS.border_thin
        )
        pygame.draw.polygon(
            screen, PALETTE["gold"],
            ((panel.centerx, ornament_y - 4),
             (panel.centerx + 4, ornament_y),
             (panel.centerx, ornament_y + 4),
             (panel.centerx - 4, ornament_y))
        )
        gap = 12
        card_width = (panel.width - 44 - gap * 2) // 3
        card_height = panel.height - 122
        card_top = panel.y + 88
        icon_specs = {
            "sword": SWORD,
            "heart": POTION,
            "coin": COIN,
            "shield": RING,
            "rune": RING,
            "potion": POTION,
            "book": RING,
            "skull": SWORD,
        }
        buttons: list[Any] = []
        mouse = pygame.mouse.get_pos()
        for index, offer in enumerate(offers):
            card = pygame.Rect(
                panel.x + 14 + index * (card_width + gap),
                card_top, card_width, card_height
            )
            color = RARITY_ACCENTS[offer.rarity]
            hovered = card.collidepoint(mouse)
            compact = card.height < 360
            icon_y = card.y + (68 if compact else 78)
            self.draw_panel(screen, card, "relic")
            if hovered:
                pygame.draw.rect(
                    screen, color, card, UI_TOKENS.border_strong
                )
            pygame.draw.line(
                screen, color, (card.x + 18, card.y + 5),
                (card.right - 18, card.y + 5), UI_TOKENS.border_thin
            )
            pygame.draw.polygon(
                screen, color,
                ((card.centerx, card.y + 2),
                 (card.centerx + 4, card.y + 6),
                 (card.centerx, card.y + 10),
                 (card.centerx - 4, card.y + 6))
            )
            rarity_chip = pygame.Rect(
                card.centerx - 42, card.y + 14, 84, 19
            )
            pygame.draw.rect(screen, PALETTE["charcoal"], rarity_chip)
            pygame.draw.rect(
                screen, color, rarity_chip, UI_TOKENS.border_thin
            )
            self.text(
                screen, offer.rarity.upper(),
                (rarity_chip.centerx, rarity_chip.centery), 9,
                color, True, True
            )
            pygame.draw.circle(
                screen, PALETTE["charcoal"],
                (card.centerx, icon_y), 27 if compact else 35
            )
            pygame.draw.circle(
                screen, PALETTE["bronze"],
                (card.centerx, icon_y), 27 if compact else 35,
                UI_TOKENS.border_thin
            )
            self.sprites.draw(
                screen, icon_specs[offer.icon],
                (card.centerx, icon_y),
                (40, 40) if compact else (54, 54)
            )
            name_lines = textwrap.wrap(
                offer.name, width=max(16, card_width // 8)
            )[:2]
            for line_index, line in enumerate(name_lines):
                self.text(
                    screen, line,
                    (card.centerx,
                     card.y + (104 if compact else 121)
                     + line_index * (18 if compact else 20)),
                    14 if compact else 16, PALETTE["ivory"], True, True
                )
            divider_y = card.y + (145 if compact else 170)
            pygame.draw.line(
                screen, PALETTE["stone_light"],
                (card.x + 14, divider_y),
                (card.right - 14, divider_y), UI_TOKENS.border_thin
            )
            description_lines = textwrap.wrap(
                offer.description, width=max(19, card_width // 7)
            )[:4]
            for line_index, line in enumerate(description_lines):
                self.text(
                    screen, line,
                    (card.x + 14,
                     card.y + (152 if compact else 181)
                     + line_index * (17 if compact else 20)),
                    10 if compact else 12, PALETTE["ivory"]
                )
            if not compact:
                category = pygame.Rect(
                    card.x + 14, card.bottom - 122,
                    card.width - 28, 26
                )
                pygame.draw.rect(
                    screen, PALETTE["charcoal"], category
                )
                pygame.draw.rect(
                    screen, PALETTE["stone_light"], category,
                    UI_TOKENS.border_thin
                )
                self.text(
                    screen, offer.category.upper(),
                    category.center, 9, PALETTE["gold"], True, True
                )
            rank = upgrade_ranks.get(offer.key, 0)
            self.text(
                screen, f"RANG {rank} -> {rank + 1}/{offer.maximum_rank}",
                (card.x + 14, card.bottom - 72),
                10 if not compact else 9, color, True
            )
            hint = synergy_hints.get(offer.key, "")
            if hint:
                pygame.draw.line(
                    screen, PALETTE["stone_light"],
                    (card.x + 14, card.bottom - 59),
                    (card.right - 14, card.bottom - 59),
                    UI_TOKENS.border_thin
                )
                hint_lines = textwrap.wrap(
                    hint, width=max(19, card_width // 7)
                )[:2]
                for line_index, line in enumerate(hint_lines):
                    self.text(
                        screen, line,
                        (card.x + 14,
                         card.bottom - 54 + line_index * 14),
                        9 if not compact else 8, PALETTE["gold"], True
                    )
            buttons.append(card)
            self.text(
                screen, f"CHOISIR [{index + 1}]",
                (card.centerx, card.bottom - 18),
                11 if not compact else 10, color, True, True
            )
        return buttons

    def draw_menu_background(self, screen: Any, delta: float) -> None:
        if pygame is None:
            return
        width, height = screen.get_size()
        self._ambient_time += min(max(delta, 0.0), 0.05)
        phase = self._ambient_time
        floor = self.grade_texture(self.sprites.tiled(
            floor_sprite("catacombs", 2), (width, height),
            tile_size=(32, 32)
        ), "catacombs")
        screen.blit(floor, (0, 0))
        wall_height = max(1, height // 3)
        backdrop = self.grade_texture(self.sprites.tiled(
            wall_sprite("blackwood"), (width, wall_height),
            int(phase * 4), tile_size=(32, 64)
        ), "blackwood")
        screen.blit(backdrop, (0, 0))
        ambience = pygame.Surface((width, height), pygame.SRCALPHA)
        ambience.fill(OVERLAYS["ambient"])
        screen.blit(ambience, (0, 0))

        center_x = int(width * 0.72)
        gate_size = self.sprites.fitted_size(GATEHOUSE, min(420, height // 2))
        self.sprites.draw(
            screen, GATEHOUSE, (center_x, int(height * 0.51)), gate_size
        )
        fog_size = self.sprites.fitted_size(CAVE_FOG, min(240, width // 4))
        fog = self.sprites.scaled(
            CAVE_FOG, fog_size, int(phase * 3)
        ).copy()
        fog.set_alpha(VISUAL_EFFECTS["fog_alpha"])
        screen.blit(
            fog, (center_x - fog_size[0] // 2,
                  int(height * 0.67) - fog_size[1] // 2)
        )
        torch_size = self.sprites.fitted_size(WALL_TORCH, 48)
        for torch_x in (int(width * 0.56), int(width * 0.88)):
            self.sprites.draw(
                screen, WALL_TORCH,
                (torch_x, int(height * 0.31)), torch_size,
                int(phase * 8)
            )
        self.draw_ambient(screen, delta)
        self.draw_vignette(
            screen, screen.get_rect(), VISUAL_EFFECTS["vignette_alpha"]
        )

    def draw_class_selector(
            self, screen: Any, classes: tuple[CharacterClass, ...],
            selected_index: int, delta: float = 0.0) -> list[Any]:
        """Draw class cards with their actual in-game character sprites."""
        if pygame is None:
            return []
        width, height = screen.get_size()
        self.draw_menu_background(screen, delta)
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill(OVERLAYS["veil_light"])
        screen.blit(veil, (0, 0))

        panel = pygame.Rect(28, 24, width - 56, height - 48)
        self.draw_panel(screen, panel, "parchment")
        self.text(
            screen, "CHOISIS TA CLASSE",
            (panel.x + 32, panel.y + 24), 28, PALETTE["gold"], True, True
        )
        self.text(
            screen,
            "Survole ou parcours les cartes pour voir le sprite de depart.",
            (panel.x + 34, panel.y + 62), 12, PALETTE["muted"]
        )

        columns = 2 if len(classes) > 1 else 1
        rows = (len(classes) + columns - 1) // columns
        gap_x, gap_y = 16, 10
        left = panel.x + 24
        card_top = panel.y + 98
        footer_height = 54
        available_width = panel.width - 48
        card_width = (available_width - gap_x * (columns - 1)) // columns
        available_height = panel.bottom - card_top - footer_height - 18
        card_height = min(
            178, (available_height - gap_y * (rows - 1)) // max(1, rows)
        )
        mouse = pygame.mouse.get_pos()
        buttons: list[Any] = []
        for index, character_class in enumerate(classes):
            column, row = index % columns, index // columns
            card = pygame.Rect(
                left + column * (card_width + gap_x),
                card_top + row * (card_height + gap_y),
                card_width, card_height
            )
            hovered = card.collidepoint(mouse)
            active = index == selected_index or hovered
            self.draw_panel(screen, card, "relic")
            pygame.draw.rect(
                screen, PALETTE["gold"] if active else PALETTE["bronze"],
                card,
                UI_TOKENS.border_strong if active else
                UI_TOKENS.border_thin
            )
            pygame.draw.line(
                screen, PALETTE["gold"] if active else PALETTE["bronze"],
                (card.x + 14, card.y + 5),
                (card.right - 14, card.y + 5), UI_TOKENS.border_thin
            )
            buttons.append(card)
            sprite_center = (
                card.x + 57, card.y + card.height // 2 + 3
            )
            self.blit_sprite(
                screen, player_sprite(character_class.key), sprite_center,
                min(106, card.height - 18)
            )
            text_x = card.x + 106
            text_width = max(16, card.width - 122)
            self.text(
                screen, character_class.name.upper(),
                (text_x, card.y + 10), 14, PALETTE["gold"], True
            )
            description_lines = textwrap.wrap(
                character_class.description,
                width=max(16, text_width // 6)
            )[:2]
            for line_index, line in enumerate(description_lines):
                self.text(
                    screen, line,
                    (text_x, card.y + 34 + line_index * 14),
                    9, PALETTE["ivory"]
                )
            stats_y = card.bottom - 34
            self.text(
                screen,
                f"PV {character_class.max_health}  ARM "
                f"{character_class.armor}",
                (text_x, stats_y), 10, PALETTE["ivory"], True
            )
            self.text(
                screen,
                f"ATQ +{character_class.weapon_damage}  "
                f"POT {character_class.potions}  BOM "
                f"{character_class.bombs}",
                (text_x, stats_y + 15), 9, PALETTE["ivory"]
            )

        back_button = pygame.Rect(
            panel.centerx - 102, panel.bottom - 47, 204, 36
        )
        self.draw_button(
            screen, back_button, "RETOUR", back_button.collidepoint(mouse)
        )
        buttons.append(back_button)
        self.text(
            screen, "FLECHES: naviguer  |  ENTREE: choisir  |  1-9: direct",
            (panel.x + 28, panel.bottom - 42), 9, PALETTE["muted"]
        )
        return buttons
