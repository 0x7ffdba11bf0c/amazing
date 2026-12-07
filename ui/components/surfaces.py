"""Reusable surfaces rendering components."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any, Optional
from ui.runtime import pygame
from ui.sprite_assets import (
    DARK_BUTTON,
    DARK_PANEL,
    DUST_MOTES,
    SpriteLibrary,
    SpriteSpec,
    floor_sprite,
    map_monster_sprite,
    monster_sprite,
    player_sprite,
    wall_sprite,
)
from ui.themes import (
    OVERLAYS,
    PALETTE,
    SURFACES,
    THEME_ACCENTS,
    TEXTURE_GRADES,
    UI_TOKENS,
    VISUAL_EFFECTS,
)
import random


class SurfaceComponents:
    def __init__(self) -> None:
        self._fonts: dict[tuple[int, bool, bool], Any] = {}
        self._text_surfaces: OrderedDict[
            tuple[str, int, bool, bool, tuple[int, int, int]], Any
        ] = OrderedDict()
        self._floors: OrderedDict[tuple[int, int, int, str], Any] = (
            OrderedDict()
        )
        self._walls: OrderedDict[
            tuple[int, int, int, int, int, str], Any
        ] = OrderedDict()
        self._panels: OrderedDict[tuple[int, int, str], Any] = (
            OrderedDict()
        )
        self._dark_frames: OrderedDict[
            tuple[SpriteSpec, int, int, int], Any
        ] = OrderedDict()
        self._vignettes: OrderedDict[tuple[int, int, int], Any] = (
            OrderedDict()
        )
        self._maze_key: Optional[tuple[Any, ...]] = None
        self._maze_surface: Any = None
        self._fog_key: Optional[tuple[Any, ...]] = None
        self._fog_surface: Any = None
        self._minimap_key: Optional[tuple[Any, ...]] = None
        self._minimap_surface: Any = None
        self.minimap_expanded = False
        self._inventory_rows: list[tuple[int, Any]] = []
        self._inventory_equipment_slots: list[tuple[str, Any]] = []
        self.player_class_key = "sentinelle"
        self.character_level = 1
        self.experience = 0
        self.biome_key = "catacombs"
        self.sprites = SpriteLibrary()
        self._ambient_time = 0.0
        self._particles = [
            (
                random.Random(index * 127 + 11).random(),
                random.Random(index * 127 + 23).random(),
                random.Random(index * 127 + 37).uniform(-0.006, 0.006),
                random.Random(index * 127 + 51).uniform(0.008, 0.03),
                1 if index % 4 else 2,
            )
            for index in range(34)
        ]

    def text(self, screen: Any, text: str, position: tuple[int, int],
             size: int = 18, color: tuple[int, int, int] = PALETTE["ivory"],
             bold: bool = False, title: bool = False) -> None:
        if pygame is None:
            return
        key = (size, bold, title)
        if key not in self._fonts:
            family = UI_TOKENS.title_font if title else UI_TOKENS.body_font
            self._fonts[key] = pygame.font.SysFont(
                family, size, bold=bold
            )
        surface_key = (text, size, bold, title, color)
        rendered = self._text_surfaces.get(surface_key)
        if rendered is None:
            rendered = self._fonts[key].render(text, True, color)
            self._text_surfaces[surface_key] = rendered
            if len(self._text_surfaces) > 512:
                self._text_surfaces.popitem(last=False)
        else:
            self._text_surfaces.move_to_end(surface_key)
        screen.blit(rendered, position)

    @staticmethod
    def grade_texture(surface: Any, biome_key: str) -> Any:
        """Subdue environmental colors with the biome's material grade."""
        graded = surface.copy()
        graded.fill(
            TEXTURE_GRADES.get(biome_key, TEXTURE_GRADES["catacombs"]),
            special_flags=pygame.BLEND_RGB_MULT
        )
        return graded

    def floor_tile(
            self, size: int, variant: int, theme: int,
            biome_key: str = "catacombs") -> Any:
        key = (
            size, variant % 8, theme % len(THEME_ACCENTS), biome_key
        )
        cached = self._floors.get(key)
        if cached is not None:
            self._floors.move_to_end(key)
            return cached
        choices = floor_sprite(biome_key, variant)
        surface = self.sprites.scaled(
            choices, (size, size), variant
        ).copy()
        surface = self.grade_texture(surface, biome_key)
        shade = pygame.Surface((size, size), pygame.SRCALPHA)
        shade.fill(OVERLAYS["floor_shade"])
        surface.blit(shade, (0, 0))
        self._floors[key] = surface
        if len(self._floors) > 128:
            self._floors.popitem(last=False)
        return surface

    def wall_tile(self, width: int, height: int, variant: int,
                  theme: int, biome_key: str = "catacombs") -> Any:
        key = (
            width, height, variant % 8, theme % 3, 1, biome_key
        )
        cached = self._walls.get(key)
        if cached is not None:
            self._walls.move_to_end(key)
            return cached
        surface = self.sprites.tiled(
            wall_sprite(biome_key), (max(1, width), max(1, height)),
            variant
        ).copy()
        surface = self.grade_texture(surface, biome_key)
        shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        shade.fill(OVERLAYS["wall_shade"])
        surface.blit(shade, (0, 0))
        width, height = surface.get_size()
        if width >= height:
            pygame.draw.line(
                surface, (*PALETTE["stone_light"], 145),
                (0, 0), (width - 1, 0), max(1, height // 8)
            )
            pygame.draw.line(
                surface, (*PALETTE["void"], 185),
                (0, height - 1), (width - 1, height - 1),
                max(1, height // 7)
            )
        else:
            pygame.draw.line(
                surface, (*PALETTE["stone_light"], 145),
                (0, 0), (0, height - 1), max(1, width // 8)
            )
            pygame.draw.line(
                surface, (*PALETTE["void"], 185),
                (width - 1, 0), (width - 1, height - 1),
                max(1, width // 7)
            )
        self._walls[key] = surface
        if len(self._walls) > 512:
            self._walls.popitem(last=False)
        return surface

    def draw_floor(self, screen: Any, position: tuple[int, int],
                   size: int, variant: int, theme: int,
                   biome_key: str = "catacombs") -> None:
        screen.blit(
            self.floor_tile(size, variant, theme, biome_key), position
        )

    def draw_wall(self, screen: Any, rect: Any, variant: int,
                  theme: int, biome_key: str = "catacombs") -> None:
        screen.blit(
            self.wall_tile(
                rect.width, rect.height, variant, theme, biome_key
            ),
            rect.topleft
        )

    def blit_sprite(
            self, screen: Any, sprite: SpriteSpec,
            center: tuple[int, int], maximum: int,
            animate: bool = True) -> None:
        frame = (
            pygame.time.get_ticks() // 150 % sprite.frames
            if animate else 0
        )
        self.sprites.draw(
            screen, sprite, center,
            self.sprites.fitted_size(sprite, maximum), frame
        )

    def draw_player_sprite(
            self, screen: Any, center: tuple[int, int],
            maximum: int, class_key: Optional[str] = None) -> None:
        self.blit_sprite(
            screen, player_sprite(class_key or self.player_class_key),
            center, maximum
        )

    def draw_monster_sprite(
            self, screen: Any, center: tuple[int, int],
            maximum: int, name: str, biome_key: str) -> None:
        self.blit_sprite(
            screen, monster_sprite(name, biome_key), center, maximum
        )

    def draw_map_monster_sprite(
            self, screen: Any, center: tuple[int, int],
            maximum: int, biome_key: str, x: int, y: int) -> None:
        self.blit_sprite(
            screen, map_monster_sprite(biome_key, x, y), center, maximum
        )

    def draw_panel(self, screen: Any, rect: Any,
                   style: str = "stone") -> None:
        if pygame is None:
            return
        key = (rect.width, rect.height, style)
        panel = self._panels.get(key)
        if panel is None:
            panel = pygame.Surface(
                (
                    max(1, rect.width + UI_TOKENS.shadow_offset_x),
                    max(1, rect.height + UI_TOKENS.shadow_offset_y),
                ),
                pygame.SRCALPHA
            )
            panel_rect = pygame.Rect(0, 0, rect.width, rect.height)
            material = SURFACES.get(style, SURFACES["stone"])
            pygame.draw.rect(
                panel,
                (*PALETTE["shadow"], UI_TOKENS.shadow_alpha),
                (
                    UI_TOKENS.shadow_offset_x,
                    UI_TOKENS.shadow_offset_y,
                    rect.width,
                    rect.height,
                ),
            )
            pygame.draw.rect(
                panel, material.face, panel_rect,
                border_radius=material.radius
            )
            if rect.width > 20 and rect.height > 20:
                seed = rect.width * 31 + rect.height * 17 + sum(
                    ord(character) for character in style
                )
                grain = random.Random(seed)
                grain_count = min(
                    VISUAL_EFFECTS["panel_grain_limit"],
                    max(
                        6,
                        rect.width * rect.height
                        // VISUAL_EFFECTS["panel_grain_area"],
                    ),
                )
                for _ in range(grain_count):
                    x = grain.randrange(
                        UI_TOKENS.space_sm,
                        rect.width - UI_TOKENS.space_sm
                    )
                    y = grain.randrange(
                        UI_TOKENS.space_sm,
                        rect.height - UI_TOKENS.space_sm
                    )
                    length = grain.randrange(1, 7)
                    pygame.draw.line(
                        panel, material.grain,
                        (x, y),                         (
                            min(
                                rect.width - UI_TOKENS.space_sm,
                                x + length
                            ),
                            y,
                        ),
                        1
                    )
            pygame.draw.rect(
                panel, material.border, panel_rect, UI_TOKENS.border_thin,
                border_radius=material.radius
            )
            inset = 2 * UI_TOKENS.space_sm
            inner = panel_rect.inflate(-inset, -inset)
            if inner.width > 0 and inner.height > 0:
                pygame.draw.rect(
                    panel, material.inset, inner, UI_TOKENS.border_thin,
                    border_radius=max(0, material.radius - 1)
                )
            corner_inset = UI_TOKENS.space_md
            for corner_x in (
                    corner_inset, rect.width - corner_inset):
                for corner_y in (
                        corner_inset, rect.height - corner_inset):
                    direction_x = 1 if corner_x == corner_inset else -1
                    direction_y = 1 if corner_y == corner_inset else -1
                    pygame.draw.line(
                        panel, material.ornament,
                        (corner_x, corner_y),
                        (corner_x + direction_x * UI_TOKENS.space_xs,
                         corner_y), 1
                    )
                    pygame.draw.line(
                        panel, material.ornament,
                        (corner_x, corner_y),
                        (corner_x,
                         corner_y + direction_y * UI_TOKENS.space_xs), 1
                    )
            pygame.draw.line(
                panel, material.inset,
                (UI_TOKENS.space_lg - UI_TOKENS.space_sm, 4),
                (
                    max(
                        UI_TOKENS.space_lg - UI_TOKENS.space_sm,
                        rect.width - UI_TOKENS.space_lg + UI_TOKENS.space_sm
                    ),
                    4,
                ),
                1
            )
            self._panels[key] = panel
            if len(self._panels) > 24:
                self._panels.popitem(last=False)
        else:
            self._panels.move_to_end(key)
        screen.blit(panel, rect.topleft)
        self.draw_asset_frame(screen, rect, DARK_PANEL, 12)

    def draw_asset_frame(
            self, screen: Any, rect: Any, sprite: SpriteSpec,
            border: int) -> None:
        """Expand a supplied pixel frame without stretching its corners."""
        key = (sprite, rect.width, rect.height, border)
        frame = self._dark_frames.get(key)
        if frame is None:
            source = self.sprites.frame(sprite)
            margin = min(
                border, (source.get_width() - 1) // 2,
                (source.get_height() - 1) // 2,
            )
            target_margin = min(
                margin, rect.width // 2, rect.height // 2
            )
            source_x = (
                0, margin, source.get_width() - margin,
                source.get_width()
            )
            source_y = (
                0, margin, source.get_height() - margin,
                source.get_height()
            )
            target_x = (
                0, target_margin, rect.width - target_margin,
                rect.width
            )
            target_y = (
                0, target_margin, rect.height - target_margin,
                rect.height
            )
            frame = pygame.Surface(rect.size, pygame.SRCALPHA)
            for row in range(3):
                for column in range(3):
                    source_rect = pygame.Rect(
                        source_x[column], source_y[row],
                        source_x[column + 1] - source_x[column],
                        source_y[row + 1] - source_y[row],
                    )
                    target_rect = pygame.Rect(
                        target_x[column], target_y[row],
                        target_x[column + 1] - target_x[column],
                        target_y[row + 1] - target_y[row],
                    )
                    if target_rect.width <= 0 or target_rect.height <= 0:
                        continue
                    patch = source.subsurface(source_rect)
                    if patch.get_size() != target_rect.size:
                        patch = pygame.transform.scale(
                            patch, target_rect.size
                        )
                    frame.blit(patch, target_rect.topleft)
            self._dark_frames[key] = frame
            if len(self._dark_frames) > 64:
                self._dark_frames.popitem(last=False)
        else:
            self._dark_frames.move_to_end(key)
        screen.blit(frame, rect.topleft)

    def draw_button(self, screen: Any, rect: Any, label: str,
                    hovered: bool = False, number: int = 0,
                    compact: bool = False, disabled: bool = False,
                    active: bool = False) -> None:
        self.draw_asset_frame(screen, rect, DARK_BUTTON, 5)
        fill = (
            PALETTE["disabled"] if disabled else
            PALETTE["leather"] if active else
            PALETTE["stone"] if hovered else
            PALETTE["charcoal"]
        )
        inner = rect.inflate(
            -2 * UI_TOKENS.space_sm, -2 * UI_TOKENS.space_sm
        )
        if inner.width > 0 and inner.height > 0:
            pygame.draw.rect(screen, fill, inner)
        edge = (
            PALETTE["muted"] if disabled else
            PALETTE["ivory"] if active else
            PALETTE["gold"] if hovered else
            PALETTE["bronze"]
        )
        pygame.draw.rect(
            screen, edge, rect,
            UI_TOKENS.border_strong if active or hovered else
            UI_TOKENS.border_thin
        )
        prefix = f"{number:02d}  " if number else ""
        self.text(
            screen, prefix + label,
            (rect.x + UI_TOKENS.space_lg, rect.centery - 8),
            13 if compact else 15,
            PALETTE["muted"] if disabled else
            PALETTE["gold"] if active else PALETTE["ivory"],
            active or (hovered and not disabled)
        )

    def draw_ambient(
            self, screen: Any, delta: float,
            bounds: Optional[Any] = None) -> None:
        width, height = screen.get_size()
        left, top = (0, 0) if bounds is None else bounds.topleft
        draw_width, draw_height = (
            (width, height) if bounds is None else bounds.size
        )
        delta = min(max(delta, 0.0), 0.05)
        updated = []
        for x, y, drift, speed, radius in self._particles:
            x = (x + drift * delta) % 1.0
            y -= speed * delta
            if y < 0:
                y = 1.0
                x = random.random()
            px = left + int(x * draw_width)
            py = top + int(y * draw_height)
            if bounds is None or bounds.collidepoint((px, py)):
                self.blit_sprite(
                    screen, DUST_MOTES, (px, py),
                    12 if radius == 1 else 18
                )
            updated.append((x, y, drift, speed, radius))
        self._particles = updated

    def draw_vignette(
            self, screen: Any, rect: Any, maximum_alpha: int) -> None:
        """Shade scene edges with a cached, restrained charcoal falloff."""
        key = (rect.width, rect.height, maximum_alpha)
        vignette = self._vignettes.get(key)
        if vignette is None:
            vignette = pygame.Surface(rect.size, pygame.SRCALPHA)
            steps = 10
            inset_step = max(1, min(rect.size) // (steps * 5))
            for index in range(steps):
                inset = index * inset_step
                ring = pygame.Rect(
                    inset, inset, rect.width - inset * 2,
                    rect.height - inset * 2
                )
                if ring.width <= 0 or ring.height <= 0:
                    break
                alpha = max(
                    0, maximum_alpha * (steps - index) // steps
                )
                pygame.draw.rect(
                    vignette, (*PALETTE["void"], alpha), ring,
                    width=inset_step,
                    border_radius=SURFACES["battle"].radius
                )
            self._vignettes[key] = vignette
            if len(self._vignettes) > 8:
                self._vignettes.popitem(last=False)
        else:
            self._vignettes.move_to_end(key)
        screen.blit(vignette, rect.topleft)
