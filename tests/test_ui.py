"""Regression tests for resizable graphical screens."""

import unittest
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, patch

from ui.application import GAME_UI, pygame
from ui.screens import battle, generator, menus
from ui.screens.common import handle_window_resize
from ui.screens import popups


class WindowResizeTests(unittest.TestCase):
    def setUp(self) -> None:
        if pygame is None:
            self.skipTest("Pygame CE is not installed")

    def test_resize_handler_clamps_to_the_supported_minimum(self) -> None:
        event = SimpleNamespace(
            type=pygame.VIDEORESIZE, w=640, h=480
        )
        with patch.object(pygame.display, "set_mode") as set_mode:
            self.assertTrue(handle_window_resize(event))

        set_mode.assert_called_once_with((800, 720), pygame.RESIZABLE)

    def test_action_menu_recalculates_click_targets_after_resize(self) -> None:
        resize = pygame.event.Event(
            pygame.VIDEORESIZE, {"w": 900, "h": 800}
        )
        click = pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            {"pos": (450, 399), "button": 1},
        )
        screen = Mock()
        screen.get_size.side_effect = [(800, 720), (900, 800)]
        clock = Mock()
        clock.get_time.return_value = 0

        with (
            patch.object(pygame.event, "get", side_effect=[[resize], [click]]),
            patch.object(pygame.display, "set_mode"),
            patch.object(pygame.display, "flip"),
            patch.object(pygame.mouse, "get_pos", return_value=(0, 0)),
            patch.object(GAME_UI, "draw_menu_background"),
            patch.object(GAME_UI, "draw_panel"),
            patch.object(GAME_UI, "draw_button"),
            patch.object(battle, "draw_text"),
        ):
            selection = battle.draw_action_menu(
                screen, clock, "TEST", "REDIMENSIONNEMENT",
                [("CONTINUER", "continue"), ("RETOUR", "back")],
            )

        self.assertEqual(selection, "continue")

    def test_help_footer_does_not_overlap_last_instruction_at_minimum_size(
            self) -> None:
        enter = pygame.event.Event(
            pygame.KEYDOWN, {"key": pygame.K_RETURN}
        )
        screen = Mock()
        screen.get_size.return_value = (800, 720)
        clock = Mock()
        clock.get_time.return_value = 0
        draw_text = Mock()

        with (
            patch.object(pygame.event, "get", return_value=[enter]),
            patch.object(pygame.display, "flip"),
            patch.object(GAME_UI, "draw_menu_background"),
            patch.object(GAME_UI, "draw_panel"),
            patch.object(menus, "draw_text", draw_text),
        ):
            self.assertTrue(menus.show_graphical_help(screen, clock))

        positions = {
            call.args[1]: call.args[2]
            for call in draw_text.call_args_list
        }
        final_instruction_y = positions[
            "Le defi quotidien partage la meme graine toute la journee."
        ][1]
        footer_y = positions["ECHAP ou ENTREE pour revenir"][1]
        self.assertLess(final_instruction_y, footer_y)

    def test_inventory_popup_restores_the_original_scene_each_frame(
            self) -> None:
        screen = pygame.Surface((800, 720))
        screen.fill((20, 40, 60))
        background_colors = []

        def draw_inventory(surface: Any, *args: Any) -> list[Any]:
            background_colors.append(surface.get_at((0, 0))[:3])
            surface.fill((90, 0, 0))
            return []

        ignored_key = pygame.event.Event(
            pygame.KEYDOWN, {"key": pygame.K_x}
        )
        close_key = pygame.event.Event(
            pygame.KEYDOWN, {"key": pygame.K_ESCAPE}
        )
        with (
            patch.object(GAME_UI, "draw_inventory_popup",
                         side_effect=draw_inventory),
            patch.object(pygame.event, "wait",
                         side_effect=[ignored_key, close_key]),
            patch.object(pygame.display, "flip"),
            patch.object(pygame.mouse, "get_pos", return_value=(0, 0)),
        ):
            result = popups.graphical_inventory_popup(
                screen, potions=0, bombs=0
            )

        self.assertEqual(result, "close")
        self.assertEqual(background_colors, [(20, 40, 60)] * 2)

    def test_settings_propagates_window_close(self) -> None:
        settings = {
            "high_contrast": False,
            "autosave_mode": "actions",
            "audio_enabled": True,
            "music_volume": 0.5,
            "effects_volume": 0.5,
        }
        with patch.object(menus, "draw_action_menu", return_value="quit"):
            self.assertTrue(menus.show_graphical_settings(
                Mock(), Mock(), settings
            ))

    def test_main_menu_exits_when_settings_propagates_window_close(
            self) -> None:
        meta = menus.validate_meta_progress(menus.META_DEFAULTS)
        with (
            patch.object(menus, "draw_action_menu", return_value="settings"),
            patch.object(menus, "show_graphical_settings", return_value=True),
        ):
            result = menus.graphical_main_menu(
                Mock(), Mock(), {"best_score": 0, "best_floor": 0},
                {}, meta
            )

        self.assertEqual(result, "quit")

    def test_class_selector_distinguishes_window_close_from_cancel(
            self) -> None:
        close = pygame.event.Event(pygame.QUIT)
        clock = Mock()
        clock.get_time.return_value = 0
        with (
            patch.object(GAME_UI, "draw_class_selector", return_value=[]),
            patch.object(pygame.event, "get", return_value=[close]),
            patch.object(pygame.display, "flip"),
        ):
            selected = menus.choose_graphical_class(Mock(), clock)

        self.assertEqual(selected, "quit")

    def test_generator_propagates_window_close(self) -> None:
        close = pygame.event.Event(pygame.QUIT)
        with (
            patch.object(
                generator.MazeGenerator, "generate",
                return_value=([[0]], [], None),
            ),
            patch.object(
                generator.MazeGenerator, "shortest_path",
                return_value=[(0, 0)],
            ),
            patch.object(generator, "draw_generator_preview"),
            patch.object(pygame.event, "get", return_value=[close]),
            patch.object(pygame.display, "flip"),
        ):
            self.assertTrue(generator.graphical_maze_generator(
                Mock(), Mock(), 8, 8
            ))


if __name__ == "__main__":
    unittest.main()
