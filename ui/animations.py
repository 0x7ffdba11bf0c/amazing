"""Small reusable UI animation and feedback helpers."""

from ui.themes import VISUAL_EFFECTS


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def ease_out_cubic(progress: float) -> float:
    value = clamp01(progress)
    return 1.0 - (1.0 - value) ** 3


def damage_flash_alpha(
        progress: float,
        peak: int = VISUAL_EFFECTS["damage_flash_peak"]) -> int:
    """Return a brief red flash opacity that fades after impact."""
    return int(clamp01(1.0 - clamp01(progress)) * peak)
