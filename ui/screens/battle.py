"""Graphical event and battle menus."""

from __future__ import annotations

from game_ui import PALETTE
from ui.application import GAME_UI, pygame
from ui.screens.common import (
    draw_text,
    handle_window_resize,
    match_background_size,
)
from ui.screens.maze import draw_graphical_maze
import time
from typing import Any, Optional
from ui.themes import OVERLAYS
from maze_generator import Grid, Cell
from gameplay.combat import ATTACKS, BATTLE_MAX_ENERGY
from ui.sprite_assets import (
    DARK_DAGGER,
    DARK_GREATSWORD,
    DARK_RUNIC_SIGIL,
    DARK_SPEAR,
    SpriteSpec,
)


ATTACK_MOVES = tuple((attack.name, attack.energy_cost) for attack in ATTACKS)
ATTACK_ICONS = (DARK_DAGGER, DARK_GREATSWORD, DARK_RUNIC_SIGIL, DARK_SPEAR)


def draw_event_menu(screen: Any, clock: Any, title: str,
                    subtitle: str, options: list[tuple[str, str]],
                    event_key: str, escape_action: str) -> str:
    """Present an illustrated event without changing its choices."""
    if pygame is None or not options:
        return "quit"

    background = screen.copy()
    selected_index = 0
    while True:
        buttons = GAME_UI.draw_event_scene(
            screen, background, event_key, title, subtitle, options,
            clock.get_time() / 1000, selected_index
        )
        pygame.display.flip()
        clock.tick(60)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if handle_window_resize(event):
                background = match_background_size(screen, background)
                break
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return escape_action
                if event.key in (pygame.K_UP, pygame.K_LEFT):
                    selected_index = (
                        selected_index - 1
                    ) % len(options)
                elif event.key in (pygame.K_DOWN, pygame.K_RIGHT):
                    selected_index = (
                        selected_index + 1
                    ) % len(options)
                elif pygame.K_1 <= event.key <= pygame.K_9:
                    option_index: int = event.key - pygame.K_1
                    if option_index < len(options):
                        return options[option_index][1]
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    return options[selected_index][1]
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                for index, rect in enumerate(buttons):
                    if rect.collidepoint(event.pos):
                        return options[index][1]


def show_boss_victory(
        screen: Any, clock: Any, boss_name: str, floor: int,
        duration: float = 1.8
        ) -> bool:
    """Celebrate a boss victory before XP choices and floor transitions."""
    if pygame is None:
        return True

    started = time.monotonic()
    while time.monotonic() - started < duration:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            handle_window_resize(event)
        width, height = screen.get_size()
        panel_width = min(680, width - 56)
        panel_height = 230
        panel = pygame.Rect(
            (width - panel_width) // 2,
            (height - panel_height) // 2,
            panel_width,
            panel_height,
        )
        screen.fill(PALETTE["void"])
        GAME_UI.draw_menu_background(
            screen, time.monotonic() - started
        )
        GAME_UI.draw_panel(screen, panel, "stone")
        draw_text(
            screen, "BOSS VAINCU",
            (panel.x + 34, panel.y + 32),
            32, PALETTE["gold"], True, True
        )
        draw_text(
            screen, f"FELICITATIONS, {boss_name} EST TOMBE.",
            (panel.x + 36, panel.y + 92),
            19, PALETTE["ivory"], True, True
        )
        draw_text(
            screen, f"ETAGE {floor} SECURISE",
            (panel.x + 36, panel.y + 139),
            15, PALETTE["muted"]
        )
        draw_text(
            screen, "La suite de votre descente commence dans un instant.",
            (panel.x + 36, panel.y + 178),
            13, PALETTE["ivory"]
        )
        pygame.display.flip()
        clock.tick(60)
    return True


def draw_action_menu(screen: Any, clock: Any, title: str,
                     subtitle: str,
                     options: list[tuple[str, str]],
                     escape_action: str = "quit",
                     activate_on_press: bool = False,
                     click_only: bool = False,
                     event_key: Optional[str] = None) -> str:
    """Display a centered, keyboard- and mouse-accessible choice menu."""
    if event_key is not None:
        return draw_event_menu(
            screen, clock, title, subtitle, options, event_key,
            escape_action
        )
    if pygame is None:
        return "quit"
    if not options:
        return "quit"

    main_menu = title == "CHOISIS TON AVENTURE"
    battle_background = screen.copy() if click_only else None
    selected_index = 0
    mouse_event = (
        pygame.MOUSEBUTTONDOWN if activate_on_press
        else pygame.MOUSEBUTTONUP
    )
    while True:
        width, height = screen.get_size()
        panel = pygame.Rect(28, 28, width - 56, height - 56)
        columns = 2 if click_only or len(options) > 4 else 1
        rows = (len(options) + columns - 1) // columns
        button_gap = 16
        if click_only:
            row_gap = 16
            choice_top = panel.y + 174
            choice_bottom = panel.bottom - 24
            available_height = choice_bottom - choice_top
            button_height = min(
                150,
                (available_height - row_gap * (rows - 1)) // rows
            )
            button_width = (panel.width - 64 - button_gap) // 2
            total_height = rows * button_height + (rows - 1) * row_gap
            button_top = choice_top + (available_height - total_height) // 2
        else:
            button_height = 48 if main_menu else 54
            row_gap = 10 if main_menu else 12
        if not click_only and main_menu:
            menu_width = int(width * 0.54)
            button_width = min(
                270,
                (menu_width - 64 - button_gap * (columns - 1)) // columns
            )
            total_height = rows * button_height + (rows - 1) * row_gap
            button_top = max(
                int(height * 0.35), height - total_height - 24
            )
        elif not click_only:
            button_width = min(
                390 if columns == 1 else 330,
                (panel.width - 72 - button_gap * (columns - 1)) // columns
            )
            total_height = rows * button_height + (rows - 1) * row_gap
            button_top = max(
                panel.top + 175,
                panel.centery + 32 - total_height // 2
            )
        buttons: list[tuple[Any, str, str, int]] = []
        for index, (label, action) in enumerate(options):
            if click_only:
                column, row = index % columns, index // columns
            else:
                column, row = index // rows, index % rows
            if main_menu:
                x = 38 + column * (button_width + button_gap)
            else:
                x = panel.centerx - (
                    columns * button_width + (columns - 1) * button_gap
                ) // 2 + column * (button_width + button_gap)
            y = button_top + row * (button_height + row_gap)
            buttons.append((
                pygame.Rect(x, y, button_width, button_height),
                label, action, index + 1
            ))

        mouse = pygame.mouse.get_pos()
        if click_only:
            if battle_background is None:
                battle_background = screen.copy()
            battle_background = match_background_size(
                screen, battle_background
            )
            screen.blit(battle_background, (0, 0))
            veil = pygame.Surface((width, height), pygame.SRCALPHA)
            veil.fill(OVERLAYS["veil"])
            screen.blit(veil, (0, 0))
        else:
            GAME_UI.draw_menu_background(screen, clock.get_time() / 1000)
        if main_menu:
            menu_backplate = pygame.Surface(
                (int(width * 0.55), height - 176), pygame.SRCALPHA
            )
            menu_backplate.fill(OVERLAYS["menu_backplate"])
            screen.blit(menu_backplate, (20, 156))
            draw_text(screen, "A-MAZE-ING", (42, 34),
                      38, PALETTE["gold"], True, True)
            draw_text(screen, title, (44, 91),
                      22, PALETTE["ivory"], True, True)
            draw_text(screen, subtitle, (44, 126),
                      12, PALETTE["muted"])
            hero_panel = pygame.Rect(
                int(width * 0.60), int(height * 0.68),
                int(width * 0.35), 124
            )
            GAME_UI.draw_panel(screen, hero_panel, "stone")
            draw_text(
                screen, "LA DESCENTE COMMENCE",
                (hero_panel.x + 22, hero_panel.y + 20),
                16, PALETTE["gold"], True, True
            )
            draw_text(
                screen, "Explore. Adapte ton equipement. Survis.",
                (hero_panel.x + 22, hero_panel.y + 53),
                11, PALETTE["ivory"]
            )
            draw_text(
                screen, "Chaque relique peut renverser un combat.",
                (hero_panel.x + 22, hero_panel.y + 78),
                10, PALETTE["muted"]
            )
        else:
            GAME_UI.draw_panel(screen, panel, "stone")
            draw_text(screen, "A-MAZE-ING", (panel.x + 42, panel.y + 32),
                      32, PALETTE["gold"], True, True)
            draw_text(screen, title, (panel.x + 44, panel.y + 84),
                      22, PALETTE["ivory"], True, True)
            draw_text(screen, subtitle, (panel.x + 44, panel.y + 119),
                      13, PALETTE["muted"])

        for rect, label, _, number in buttons:
            hovered = rect.collidepoint(mouse)
            GAME_UI.draw_button(
                screen, rect, label, hovered,
                0 if click_only else number, compact=main_menu,
                active=hovered if click_only
                else number - 1 == selected_index
            )

        pygame.display.flip()
        clock.tick(60 if activate_on_press else 30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if handle_window_resize(event):
                break
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return escape_action
                if click_only:
                    continue
                if event.key in (pygame.K_UP, pygame.K_LEFT):
                    selected_index = (selected_index - 1) % len(options)
                    continue
                if event.key in (pygame.K_DOWN, pygame.K_RIGHT):
                    selected_index = (selected_index + 1) % len(options)
                    continue
                if pygame.K_1 <= event.key <= pygame.K_9:
                    option_index: int = event.key - pygame.K_1
                    if option_index < len(options):
                        return options[option_index][1]
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    return options[selected_index][1]
            if event.type == mouse_event and event.button == 1:
                for rect, _, action, _ in buttons:
                    if rect.collidepoint(event.pos):
                        return action


def choose_battle_command(screen: Any, clock: Any, group: int,
                          is_boss: bool, potions: int, bombs: int,
                          credits: int) -> Optional[str]:
    """Translate a large battle command into its existing action key."""
    if group == 1:
        return "1"
    if group == 3:
        return "6"
    if group == 2:
        options = []
        if potions > 0:
            options.append((f"POTION  x{potions}", "2"))
        if bombs > 0:
            options.append((f"BOMBE  x{bombs}", "4"))
        title = "OBJETS DE COMBAT"
        subtitle = "Choisis une ressource a utiliser."
    elif group == 4:
        options = []
        if is_boss and credits >= 2:
            options.append(("DEFI  -2 CREDITS", "3"))
        if not is_boss:
            options.append(("FUITE  55% DE CHANCE", "3"))
        options.extend((
            ("REPOS  +4 ENERGIE", "5"),
            ("GARDER  REDUIRE LE PROCHAIN COUP", "7"),
        ))
        title = "TACTIQUE"
        subtitle = (
            "Le defi du boss coute 2 credits."
            if is_boss else
            "Fuir est incertain; la garde amortit le prochain coup."
        )
    else:
        return None

    options.append(("RETOUR AU COMBAT", "cancel"))
    selection = draw_action_menu(
        screen, clock, title, subtitle, options, escape_action="cancel",
        activate_on_press=True, click_only=True
    )
    if selection in ("cancel", "quit"):
        return "quit" if selection == "quit" else None
    return selection


def choose_battle_attack(
        screen: Any, grid: Grid, entry: Cell, exit_: Cell, position: Cell,
        monsters: set[Cell], treasures: set[Cell], level: int,
        enemy_name: str, enemy_health: int, enemy_max_health: int,
        health: int, max_health: int, potions: int, bombs: int, credits: int,
        energy: int, is_boss: bool, event_log: list[str],
        discovered: set[Cell], run_started_at: float,
        weapon_damage: int = 0, armor: int = 0,
        enemy_intent: str = "",
        enemy_sprite: Optional[SpriteSpec] = None,
        monster_sprite_origins: Optional[
            dict[Cell, Cell]
        ] = None
        ) -> tuple[Optional[int], bool]:
    """Present four attack techniques and return the selected move."""
    attack_commands = [name for name, _ in ATTACK_MOVES]
    disabled = {
        index + 1 for index, (_, cost) in enumerate(ATTACK_MOVES)
        if energy < cost
    }

    while True:
        draw_graphical_maze(
            screen, grid, entry, exit_, position, monsters, treasures,
            level, health, max_health, potions, bombs, credits,
            event_log=event_log, discovered=discovered,
            elapsed_seconds=int(time.monotonic() - run_started_at),
            armor=armor, weapon_damage=weapon_damage,
            monster_sprite_origins=monster_sprite_origins
        )
        buttons = GAME_UI.draw_battle_scene(
            screen, enemy_name, enemy_health, enemy_max_health,
            health, max_health, potions, bombs, credits,
            attack_commands, disabled, None, is_boss, event_log,
            energy=energy, max_energy=BATTLE_MAX_ENERGY,
            command_title="CHOIX D'ATTAQUE", armor=armor,
            weapon_damage=weapon_damage, enemy_intent=enemy_intent,
            enemy_sprite=enemy_sprite,
            command_subtitles={
                index + 1: f"COUT : {cost} EN"
                for index, (_, cost) in enumerate(ATTACK_MOVES)
            },
            command_icons={
                index + 1: icon
                for index, icon in enumerate(ATTACK_ICONS)
            },
        )
        pygame.display.flip()

        event = wait_for_battle_input()
        if event.type == pygame.QUIT:
            return None, True
        if event.type == pygame.KEYDOWN:
            if getattr(event, "repeat", False):
                continue
            key = pygame.key.name(event.key).lower()
            if key == "escape":
                return None, False
            continue
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            selected = next(
                (index + 1 for index, rect in enumerate(buttons)
                 if rect.collidepoint(event.pos)),
                0
            )
            if not selected:
                continue
        else:
            continue

        if selected not in disabled:
            return selected, False


def wait_for_battle_input() -> Any:
    """Drain queued pointer motion before waiting for a real combat input."""
    while True:
        events = pygame.event.get()
        if not events:
            events = [pygame.event.wait()]
            events.extend(pygame.event.get())
        resized = False
        for pending in events:
            resized = handle_window_resize(pending) or resized
        if resized:
            continue
        event = next(
            (
                pending for pending in events
                if pending.type == pygame.QUIT
                or (
                    pending.type == pygame.MOUSEBUTTONDOWN
                    and getattr(pending, "button", 0) == 1
                )
                or (
                    pending.type == pygame.KEYDOWN
                    and pending.key == pygame.K_ESCAPE
                    and not getattr(pending, "repeat", False)
                )
            ),
            None
        )
        if event is not None:
            return event
