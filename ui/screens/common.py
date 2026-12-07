"""Common graphical screen helpers."""

from typing import Any

from game_ui import PALETTE
from ui.application import GAME_UI, pygame


def handle_window_resize(event: Any) -> bool:
    """Apply the shared minimum size for a resizable game window."""
    if pygame is None or event.type != pygame.VIDEORESIZE:
        return False
    pygame.display.set_mode(
        (max(800, event.w), max(720, event.h)), pygame.RESIZABLE
    )
    return True


def match_background_size(screen: Any, background: Any) -> Any:
    """Keep a captured scene aligned with the current display surface."""
    size = screen.get_size()
    if pygame is None or background.get_size() == size:
        return background
    return pygame.transform.smoothscale(background, size)


def draw_text(screen: Any, text: str, position: tuple[int, int],
              size: int = 20, color: tuple[int, int, int] =
              PALETTE["ivory"], bold: bool = False,
              title: bool = False) -> None:
    """Draw cached title or interface text through the UI renderer."""
    GAME_UI.text(screen, text, position, size, color, bold, title)
