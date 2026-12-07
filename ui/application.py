"""Shared application-level UI and audio instances."""

from audio import AudioManager
from game_ui import GothicUI
from ui.runtime import pygame

__all__ = ["AUDIO", "GAME_UI", "pygame"]

GAME_UI = GothicUI()
AUDIO = AudioManager()
