"""Compatibility facade for the modular Gothic Pygame renderer."""

from ui.components.battle import BattleComponents
from ui.components.events_inventory import EventInventoryComponents
from ui.components.maze import MazeComponents
from ui.components.menus import MenuComponents
from ui.runtime import pygame
from ui.themes import PALETTE, THEME_ACCENTS


class GothicUI(
        EventInventoryComponents, MenuComponents, BattleComponents,
        MazeComponents):
    """Compose rendering components while preserving the legacy API."""


__all__ = ["GothicUI", "PALETTE", "THEME_ACCENTS", "pygame"]
