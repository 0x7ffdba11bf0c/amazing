"""Central dark-fantasy design tokens for the Pygame interface."""

from dataclasses import dataclass
from typing import Any


Color = tuple[int, int, int]
ColorWithAlpha = tuple[int, int, int, int]


PALETTE: dict[str, Color] = {
    "void": (16, 15, 14),
    "charcoal": (23, 21, 19),
    "stone": (36, 29, 24),
    "stone_light": (73, 53, 41),
    "mortar": (16, 15, 14),
    "leather": (73, 53, 41),
    "iron": (39, 36, 32),
    "bronze": (128, 97, 61),
    "gold": (179, 151, 99),
    "ivory": (216, 203, 176),
    "muted": (119, 115, 109),
    "blood": (112, 46, 43),
    "wine": (55, 33, 30),
    "mystic": (66, 90, 112),
    "cold": (66, 90, 112),
    "moss": (49, 83, 63),
    "disabled": (48, 42, 36),
    "shadow": (7, 6, 5),
}


@dataclass(frozen=True)
class PanelMaterial:
    """Surface colors for reusable stone, iron and parchment-like panels."""

    face: Color
    grain: Color
    border: Color
    inset: Color
    ornament: Color
    radius: int


SURFACES: dict[str, PanelMaterial] = {
    "stone": PanelMaterial(
        face=(30, 25, 21),
        grain=(43, 35, 29),
        border=PALETTE["bronze"],
        inset=(61, 48, 36),
        ornament=PALETTE["gold"],
        radius=4,
    ),
    "battle": PanelMaterial(
        face=(24, 21, 19),
        grain=(38, 32, 27),
        border=(105, 78, 51),
        inset=(52, 42, 34),
        ornament=PALETTE["bronze"],
        radius=2,
    ),
    "relic": PanelMaterial(
        face=(28, 23, 19),
        grain=(45, 35, 27),
        border=PALETTE["bronze"],
        inset=(67, 51, 37),
        ornament=PALETTE["gold"],
        radius=3,
    ),
    "parchment": PanelMaterial(
        face=(37, 29, 23),
        grain=(52, 41, 31),
        border=PALETTE["gold"],
        inset=(75, 58, 42),
        ornament=PALETTE["ivory"],
        radius=4,
    ),
}


@dataclass(frozen=True)
class DesignTokens:
    """Shared spacing, shape, state, motion and typography values."""

    space_xs: int = 4
    space_sm: int = 8
    space_md: int = 12
    space_lg: int = 20
    space_xl: int = 28
    radius_sm: int = 2
    radius_md: int = 4
    radius_lg: int = 6
    border_thin: int = 1
    border_strong: int = 2
    shadow_offset_x: int = 5
    shadow_offset_y: int = 7
    shadow_alpha: int = 190
    overlay_alpha: int = 205
    transition_seconds: float = 0.16
    title_font: str = "georgia, book antiqua, palatino linotype, serif"
    body_font: str = "segoeui, arial, sans"
    mono_font: str = "consolas, courier new, monospace"


UI_TOKENS = DesignTokens()

VISUAL_EFFECTS: dict[str, int] = {
    "panel_grain_limit": 80,
    "panel_grain_area": 9000,
    "bar_highlight": 22,
    "fog_alpha": 115,
    "monster_glow_alpha": 22,
    "boss_glow_alpha": 34,
    "glow_outline_alpha": 75,
    "damage_flash_peak": 180,
    "vignette_alpha": 58,
}

TEXTURE_GRADES: dict[str, Color] = {
    "catacombs": (225, 202, 160),
    "blackwood": (218, 208, 184),
    "ashlands": (235, 210, 175),
    "frostcrypt": (195, 210, 225),
    "abyss": (205, 198, 195),
    "glasswake": (190, 211, 220),
}


RARITY_ACCENTS: dict[str, Color] = {
    "common": PALETTE["ivory"],
    "uncommon": PALETTE["moss"],
    "rare": PALETTE["cold"],
    "epic": PALETTE["gold"],
    "legendary": PALETTE["blood"],
}

THEME_ACCENTS: tuple[Any, ...] = (
    PALETTE["bronze"],
    PALETTE["moss"],
    PALETTE["mystic"],
)

OVERLAYS: dict[str, ColorWithAlpha] = {
    "veil": (*PALETTE["void"], UI_TOKENS.overlay_alpha),
    "veil_light": (*PALETTE["void"], 145),
    "menu_backplate": (*PALETTE["void"], 175),
    "ambient": (*PALETTE["void"], 92),
    "arena_shade": (*PALETTE["void"], 48),
    "floor_shade": (*PALETTE["void"], 105),
    "wall_shade": (*PALETTE["void"], 48),
    "drag_ghost": (*PALETTE["void"], 180),
    "glow_subtle": (*PALETTE["gold"], 24),
}
