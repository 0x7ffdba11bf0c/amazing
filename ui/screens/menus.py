"""Graphical help, status, character and pause screens."""

from __future__ import annotations

import textwrap

from audio import normalize_audio_settings
from core.app_services import (
    RUN_SAVE_PATH,
    load_run_history,
    save_app_settings,
    save_meta_progress,
)
from entities.monsters import MONSTERS
from game_ui import PALETTE
from gameplay.classes import PLAYABLE_CLASSES, UNLOCKABLE_CLASSES
from gameplay.modes import MODES
from gameplay.progression import available_skills, experience_to_next_level
from gameplay.run_builds import UpgradeDefinition, synergy_hint
from progression.meta_progression import (
    ACHIEVEMENTS,
    CLASS_UNLOCKS,
    META_DEFAULTS,
    MODE_UNLOCKS,
    UPGRADES as META_UPGRADES,
    purchase_class_unlock,
    purchase_upgrade,
    validate_meta_progress,
)
from save_manager import SAVE_SLOT_COUNT, has_save, save_path_for_slot
from typing import Any, Optional
from ui.application import AUDIO, GAME_UI, pygame
from ui.screens.battle import draw_action_menu
from ui.screens.common import draw_text, handle_window_resize
from ui.screens.generator import graphical_maze_generator
from ui.themes import UI_TOKENS


def show_graphical_help(screen: Any, clock: Any) -> bool:
    """Show controls and the endless-run rules until the player returns."""
    if pygame is None:
        return False
    while True:
        width, height = screen.get_size()
        GAME_UI.draw_menu_background(screen, clock.get_time() / 1000)
        panel_width = min(620, width - 40)
        panel = pygame.Rect(
            (width - panel_width) // 2, 72, panel_width, height - 144
        )
        GAME_UI.draw_panel(screen, panel, "stone")
        draw_text(screen, "COMMENT JOUER", (panel.x + 38, panel.y + 30),
                  28, PALETTE["gold"], True, True)
        instructions = (
            "Explore le labyrinthe et atteins le portail dore.",
            "Combats les monstres, ouvre les coffres et gagne des credits.",
            "Chaque boss vaincu ouvre un nouvel etage genere a l'infini.",
            "",
            "Fleches ou WASD  : se deplacer",
            "TAB               : fiche personnage et build",
            "I                 : inventaire et equipement",
            "CLIC combat       : ATTAQUE, OBJETS, TALENT, TACTIQUE",
            "Les actions de combat se choisissent a la souris.",
            "ECHAP revient au combat ou ouvre la pause.",
            "C                 : activer le contraste renforce",
            "Maintiens une direction pour avancer.",
            "ECHAP             : pause / reprendre",
            "",
            "Les coffres et les monstres rapportent des points.",
            "Le defi quotidien partage la meme graine toute la journee.",
        )
        instruction_top = 158
        footer_y = panel.bottom - 34
        instruction_gap = min(
            30,
            (footer_y - 32 - instruction_top)
            // max(1, len(instructions) - 1),
        )
        for index, line in enumerate(instructions):
            draw_text(
                screen, line,
                (width // 2 - 230, instruction_top + index * instruction_gap),
                14, PALETTE["ivory"]
            )
        draw_text(screen, "ECHAP ou ENTREE pour revenir",
                  (width // 2 - 150, footer_y), 13,
                  PALETTE["muted"], True)
        pygame.display.flip()
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if handle_window_resize(event):
                break
            if event.type == pygame.KEYDOWN and event.key in (
                    pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                return True


def show_graphical_page(screen: Any, clock: Any, title: str,
                        lines: list[str]) -> bool:
    """Display a short parchment-style archive page until dismissed."""
    while True:
        width, height = screen.get_size()
        panel_width = min(660, width - 40)
        panel = pygame.Rect(
            (width - panel_width) // 2, 72, panel_width, height - 144
        )
        GAME_UI.draw_menu_background(screen, clock.get_time() / 1000)
        GAME_UI.draw_panel(screen, panel, "parchment")
        draw_text(screen, title, (panel.x + 38, panel.y + 32), 25,
                  PALETTE["gold"], True, True)
        for index, line in enumerate(lines):
            draw_text(screen, line, (panel.x + 38, panel.y + 92 + index * 30),
                      14, PALETTE["ivory"])
        draw_text(screen, "ECHAP / ENTREE POUR REVENIR",
                  (panel.x + 38, panel.bottom - 42), 11,
                  PALETTE["muted"], True)
        pygame.display.flip()
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if handle_window_resize(event):
                break
            if event.type == pygame.KEYDOWN and event.key in (
                    pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                return True


def show_graphical_run_status(
        screen: Any, clock: Any, lines: list[str]) -> bool:
    """Display the full run build and progression in keyboard pages."""
    section_titles = {
        "STATISTIQUES", "PROGRESSION", "BONUS CUMULES DU BUILD",
        "AMELIORATIONS ACQUISES", "SYNERGIES ACTIVEES",
    }
    wrapped_lines = [
        (wrapped, line in section_titles)
        for line in lines
        for wrapped in (
            textwrap.wrap(line, width=96) or [""]
        )
    ]
    visible_rows = 13
    page_count = max(
        1, (len(wrapped_lines) + visible_rows - 1) // visible_rows
    )
    page = 0
    while True:
        start = page * visible_rows
        visible = wrapped_lines[start:start + visible_rows]
        width, height = screen.get_size()
        panel = pygame.Rect(28, 28, width - 56, height - 56)
        GAME_UI.draw_menu_background(screen, clock.get_time() / 1000)
        GAME_UI.draw_panel(screen, panel, "stone")
        draw_text(
            screen, "CHRONIQUE DU HEROS",
            (panel.x + 32, panel.y + 22), 24, PALETTE["gold"], True, True
        )
        draw_text(
            screen, "Statistiques, progression et details du build",
            (panel.x + 34, panel.y + 55), 11, PALETTE["muted"]
        )
        content_top = panel.y + 88
        row_height = 35
        for index, (line, is_heading) in enumerate(visible):
            row_y = content_top + index * row_height
            row_rect = pygame.Rect(
                panel.x + 26, row_y, panel.width - 52, row_height - 3
            )
            if is_heading:
                pygame.draw.rect(
                    screen, PALETTE["stone"], row_rect,
                    border_radius=UI_TOKENS.radius_md
                )
                pygame.draw.rect(
                    screen, PALETTE["bronze"], row_rect,
                    UI_TOKENS.border_thin,
                    border_radius=UI_TOKENS.radius_md
                )
            else:
                pygame.draw.line(
                    screen, PALETTE["stone_light"],
                    (row_rect.x + 8, row_rect.bottom),
                    (row_rect.right - 8, row_rect.bottom), 1
                )
            draw_text(
                screen, line,
                (row_rect.x + 12, row_rect.y + 8),
                12 if is_heading else 11,
                PALETTE["gold"] if is_heading else PALETTE["ivory"],
                is_heading
            )
        draw_text(
            screen,
            f"PAGE {page + 1}/{page_count}  |  FLECHES: NAVIGUER",
            (panel.x + 32, panel.bottom - 62), 10, PALETTE["gold"], True
        )
        draw_text(
            screen, "TAB / ECHAP / ENTREE : FERMER",
            (panel.x + 32, panel.bottom - 40), 10, PALETTE["muted"], True
        )
        pygame.display.flip()
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if handle_window_resize(event):
                break
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (
                    pygame.K_TAB, pygame.K_ESCAPE, pygame.K_RETURN,
                    pygame.K_SPACE):
                return True
            if event.key in (pygame.K_LEFT, pygame.K_UP):
                page = (page - 1) % page_count
            elif event.key in (pygame.K_RIGHT, pygame.K_DOWN):
                page = (page + 1) % page_count


def show_graphical_bestiary(
        screen: Any, clock: Any, discovered_keys: list[str]) -> bool:
    """Browse discovered monster families across all saved runs."""
    discovered = set(discovered_keys)
    page_size = 13
    page_count = max(1, (len(MONSTERS) + page_size - 1) // page_size)
    discovered_count = sum(
        monster.key in discovered for monster in MONSTERS
    )
    page = 0
    while True:
        start = page * page_size
        visible = MONSTERS[start:start + page_size]
        width, height = screen.get_size()
        panel_width = min(660, width - 40)
        panel = pygame.Rect(
            (width - panel_width) // 2, 72, panel_width, height - 144
        )
        GAME_UI.draw_menu_background(screen, clock.get_time() / 1000)
        GAME_UI.draw_panel(screen, panel, "parchment")
        draw_text(
            screen,
            f"BESTIAIRE  {discovered_count}/{len(MONSTERS)}",
            (panel.x + 38, panel.y + 32), 25, PALETTE["gold"], True, True
        )
        for index, monster in enumerate(visible):
            entry = (
                f"{monster.biome.upper()} | "
                f"{monster.name}{' (RARE)' if monster.rare else ''}"
                if monster.key in discovered
                else f"{monster.biome.upper()} | ???"
            )
            draw_text(
                screen, entry,
                (panel.x + 38, panel.y + 92 + index * 30),
                14, PALETTE["ivory"]
            )
        draw_text(
            screen,
            f"PAGE {page + 1}/{page_count}  |  FLECHES POUR NAVIGUER",
            (panel.x + 38, panel.bottom - 64), 11, PALETTE["muted"], True
        )
        draw_text(
            screen, "ECHAP / ENTREE POUR REVENIR",
            (panel.x + 38, panel.bottom - 42), 11, PALETTE["muted"], True
        )
        pygame.display.flip()
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if handle_window_resize(event):
                break
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN,
                             pygame.K_SPACE):
                return True
            if event.key in (pygame.K_LEFT, pygame.K_UP):
                page = (page - 1) % page_count
            elif event.key in (pygame.K_RIGHT, pygame.K_DOWN):
                page = (page + 1) % page_count


def choose_graphical_class(
        screen: Any, clock: Any,
        meta: Optional[dict[str, Any]] = None) -> Optional[str]:
    """Preview each class sprite and choose a starting loadout."""
    if pygame is None:
        return None
    unlocked_classes = (
        meta["unlocked_classes"] if meta is not None else []
    )
    available_classes = PLAYABLE_CLASSES + tuple(
        character_class for character_class in UNLOCKABLE_CLASSES
        if character_class.key in unlocked_classes
    )
    selected_index = 0
    while True:
        buttons = GAME_UI.draw_class_selector(
            screen, available_classes, selected_index,
            clock.get_time() / 1000
        )
        pygame.display.flip()
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if handle_window_resize(event):
                break
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    return None
                if event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    row_start = selected_index // 2 * 2
                    row_end = min(row_start + 2, len(available_classes))
                    target = (
                        selected_index - 1
                        if event.key == pygame.K_LEFT
                        else selected_index + 1
                    )
                    if target < row_start or target >= row_end:
                        target = selected_index
                    selected_index = target
                    continue
                if event.key in (pygame.K_UP, pygame.K_DOWN):
                    columns = 2 if len(available_classes) > 1 else 1
                    row = selected_index // columns
                    row_count = (
                        len(available_classes) + columns - 1
                    ) // columns
                    direction = (
                        -1 if event.key == pygame.K_UP else 1
                    )
                    target_row = (row + direction) % row_count
                    target = target_row * columns + selected_index % columns
                    if target >= len(available_classes):
                        target = target_row * columns
                    selected_index = target
                    continue
                if pygame.K_1 <= event.key <= pygame.K_9:
                    class_index: int = int(event.key - pygame.K_1)
                    if class_index < len(available_classes):
                        return available_classes[class_index].key
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    return available_classes[selected_index].key
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                for index, rect in enumerate(buttons):
                    if rect.collidepoint(event.pos):
                        if index < len(available_classes):
                            return available_classes[index].key
                        return None


def choose_graphical_skill(
        screen: Any, clock: Any, character_class: str,
        character_level: int, experience: int,
        skill_ranks: dict[str, int], skill_points: int
        ) -> Optional[str]:
    """Offer only class skills currently legal to unlock."""
    skills = available_skills(
        character_class, skill_ranks, character_level, skill_points
    )
    options = [
        (f"{skill.name} | {skill.description}", skill.key)
        for skill in skills
    ]
    options.append(("FERMER", "back"))
    selected = draw_action_menu(
        screen, clock, "ARBRE DE TALENTS",
        f"{character_class.upper()} | Niveau {character_level} | "
        f"XP {experience}/{experience_to_next_level(character_level)} | "
        f"{skill_points} point(s) disponible(s)",
        options
    )
    if selected == "quit":
        return "quit"
    if selected == "back":
        return None
    return selected


def choose_graphical_upgrade(
        screen: Any, level: int,
        offers: tuple[UpgradeDefinition, ...],
        upgrade_ranks: dict[str, int]) -> Optional[str]:
    """Keep the level-up choice modal until a card is selected or quit."""
    if pygame is None:
        return None
    hints = {
        offer.key: synergy_hint(offer.key, upgrade_ranks)
        for offer in offers
    }
    while True:
        buttons = GAME_UI.draw_upgrade_choice(
            screen, level, offers, hints, upgrade_ranks
        )
        pygame.display.flip()
        event = pygame.event.wait()
        if event.type == pygame.QUIT:
            return None
        if handle_window_resize(event):
            continue
        if event.type == pygame.KEYDOWN:
            if getattr(event, "repeat", False):
                continue
            if pygame.K_1 <= event.key <= pygame.K_3:
                index = int(event.key - pygame.K_1)
                if index < len(offers):
                    return offers[index].key
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for index, rect in enumerate(buttons):
                if rect.collidepoint(event.pos) and index < len(offers):
                    return offers[index].key


def graphical_pause_menu(screen: Any, clock: Any) -> str:
    """Pause the run and offer resume or return actions."""
    return draw_action_menu(
        screen, clock, "PAUSE", "La run reprend la ou tu l'as interrompue.",
        [("REPRENDRE", "resume"),
         ("RETOUR AU MENU", "menu"),
         ("QUITTER LE JEU", "quit")]
    )


def show_graphical_settings(screen: Any, clock: Any,
                            settings: dict[str, Any]) -> bool:
    """Allow display, autosave and audio preferences to persist."""
    settings.update(normalize_audio_settings(settings))
    while True:
        contrast = "ACTIVE" if settings["high_contrast"] else "DESACTIVE"
        autosave = (
            "CHAQUE ACTION" if settings["autosave_mode"] == "actions"
            else "A CHAQUE ETAGE"
        )
        audio = "ACTIVE" if settings["audio_enabled"] else "DESACTIVE"
        music_volume = round(settings["music_volume"] * 100)
        effects_volume = round(settings["effects_volume"] * 100)
        music_track = settings.get("music_track", "")
        music_label = music_track if music_track else "PROCEDURALE"
        action = draw_action_menu(
            screen, clock, "PARAMETRES",
            "Lisibilite, sauvegardes et audio",
            [(f"CONTRASTE RENFORCE: {contrast}", "contrast"),
             (f"AUTOSAUVEGARDE: {autosave}", "autosave"),
             (f"MUSIQUE DE FOND: {music_label}", "music_track"),
             (f"VOLUME MUSIQUE: {music_volume}%", "music"),
             (f"VOLUME EFFETS: {effects_volume}%", "effects"),
             (f"AUDIO: {audio}", "audio"),
             ("RETOUR", "back")]
        )
        if action == "quit":
            return True
        if action == "contrast":
            settings["high_contrast"] = not settings["high_contrast"]
            save_app_settings(settings)
        elif action == "autosave":
            settings["autosave_mode"] = (
                "floor" if settings["autosave_mode"] == "actions"
                else "actions"
            )
            save_app_settings(settings)
        elif action in ("music", "effects"):
            volume_key = (
                "music_volume" if action == "music" else "effects_volume"
            )
            current_volume = settings[volume_key]
            settings[volume_key] = (
                0.0 if current_volume >= 1.0
                else round(min(1.0, current_volume + 0.25), 2)
            )
            save_app_settings(settings)
            AUDIO.configure(settings)
        elif action == "audio":
            settings["audio_enabled"] = not settings["audio_enabled"]
            save_app_settings(settings)
            AUDIO.configure(settings)
        elif action == "music_track":
            track_options = [("MUSIQUE PROCEDURALE", "track:")]
            track_options.extend(
                (track, f"track:{track}")
                for track in AUDIO.music_tracks()
            )
            track_selection = draw_action_menu(
                screen, clock, "BANDE-SONORE",
                "Choisis un MP3 place directement dans le dossier audio.",
                track_options + [("RETOUR", "back")]
            )
            if track_selection == "quit":
                return True
            if track_selection.startswith("track:"):
                settings["music_track"] = track_selection.split(
                    ":", 1
                )[1]
                save_app_settings(settings)
                AUDIO.configure(settings)
        elif action == "back":
            return False
        else:
            return False


def choose_graphical_save_slot(
        screen: Any, clock: Any, mode: str) -> Optional[int] | str:
    """Select a run slot and require confirmation before replacing a save."""
    options = []
    for slot in range(1, SAVE_SLOT_COUNT + 1):
        path = save_path_for_slot(RUN_SAVE_PATH, slot)
        occupied = has_save(path)
        if mode == "continue" and not occupied:
            continue
        label = f"EMPLACEMENT {slot}"
        if mode != "continue" and occupied:
            label = f"SLOT {slot} - OCCUPE"
        options.append((label, f"slot:{slot}"))
    options.append(("RETOUR", "back"))

    action = draw_action_menu(
        screen, clock,
        "REPRENDRE UNE RUN" if mode == "continue"
        else "CHOISIR UN EMPLACEMENT",
        (
            "Les emplacements 2 et 3 sont independants du fichier historique."
            if mode == "continue"
            else "Les emplacements occupes demanderont confirmation "
                 "avant remplacement."
        ),
        options
    )
    if action == "quit":
        return "quit"
    if action == "back":
        return None
    try:
        slot = int(action.split(":", 1)[1])
    except (IndexError, ValueError):
        return None

    if mode != "continue" and has_save(
            save_path_for_slot(RUN_SAVE_PATH, slot)):
        confirmation = draw_action_menu(
            screen, clock, "REMPLACER LA SAUVEGARDE ?",
            f"L'emplacement {slot} contient deja une run.",
            [("OUI, REMPLACER", "replace"), ("ANNULER", "cancel")]
        )
        if confirmation == "quit":
            return "quit"
        if confirmation != "replace":
            return None
    return slot


def show_meta_progression_menu(
        screen: Any, clock: Any, meta: dict[str, Any]) -> bool:
    """Show permanent upgrades and persist purchases before applying them."""
    status = "Les fragments se gagnent en vainquant des boss."
    while True:
        unlocked = meta["unlocked_upgrades"]
        options = [
            (f"{name} - {cost} FRAGMENTS", upgrade_id)
            for upgrade_id, (name, cost, _) in META_UPGRADES.items()
            if upgrade_id not in unlocked
        ]
        options.extend(
            (f"CLASSE {name} - {cost} FRAGMENTS",
             f"class:{class_id}")
            for class_id, (name, cost) in CLASS_UNLOCKS.items()
            if class_id not in meta["unlocked_classes"]
        )
        options.extend([
            ("SUCCES ET AMELIORATIONS", "progress"),
            ("RETOUR", "back"),
        ])
        action = draw_action_menu(
            screen, clock, "PROGRESSION PERMANENTE",
            f"Fragments: {meta['shards']}  |  {status}",
            options,
        )
        if action == "quit":
            return True
        if action == "back":
            return False
        if action == "progress":
            achievements = [
                ACHIEVEMENTS[achievement]
                for achievement in meta["achievements"]
                if achievement in ACHIEVEMENTS
            ]
            upgrades = [
                META_UPGRADES[upgrade_id][0]
                for upgrade_id in meta["unlocked_upgrades"]
            ]
            classes = [
                CLASS_UNLOCKS[class_id][0]
                for class_id in meta["unlocked_classes"]
            ]
            modes = [
                MODE_UNLOCKS[mode_id]
                for mode_id in meta["unlocked_modes"]
            ]
            lines = ["Succes:"]
            lines.extend(
                achievements or ["Aucun succes pour le moment."]
            )
            lines.extend(["", "Ameliorations permanentes:"])
            lines.extend(upgrades or ["Aucune amelioration debloquee."])
            lines.extend(["", "Classes debloquees:"])
            lines.extend(classes or ["Aucune classe bonus debloquee."])
            lines.extend(["", "Modes debloques:"])
            lines.extend(modes or ["Aucun mode bonus debloque."])
            if not show_graphical_page(
                    screen, clock, "PROGRESSION", lines):
                return True
            continue
        try:
            if action.startswith("class:"):
                class_id = action.split(":", 1)[1]
                updated = purchase_class_unlock(meta, class_id)
                unlocked_name = CLASS_UNLOCKS[class_id][0]
            else:
                updated = purchase_upgrade(meta, action)
                unlocked_name = META_UPGRADES[action][0]
        except ValueError as error:
            status = str(error)
            continue
        if save_meta_progress(updated):
            meta.clear()
            meta.update(updated)
            status = f"{unlocked_name} debloquee."
        else:
            status = "Echec de sauvegarde; achat non applique."


def graphical_main_menu(
        screen: Any, clock: Any, profile: dict[str, int],
        settings: dict[str, Any],
        meta: Optional[dict[str, Any]] = None) -> str:
    """Route the main-menu pages and return a selected run mode."""
    if meta is None:
        meta = validate_meta_progress(META_DEFAULTS)
    while True:
        options = [
            (MODES["endless"].name, "endless"),
            (MODES["story"].name, "story"),
            (MODES["exploration"].name, "exploration"),
            (MODES["daily"].name, "daily"),
        ]
        if "nightmare" in meta["unlocked_modes"]:
            options.append((MODES["nightmare"].name, "nightmare"))
        else:
            options.append((
                "CAUCHEMAR VERROUILLE", "nightmare_locked"
            ))
        if any(
                has_save(save_path_for_slot(RUN_SAVE_PATH, slot))
                for slot in range(1, SAVE_SLOT_COUNT + 1)):
            options.append(("CONTINUER", "continue"))
        options.extend([
            ("DEFI QUOTIDIEN", "daily"),
            ("GENERATEUR", "generator"),
            ("PROGRESSION", "meta"),
            (f"BESTIAIRE ({len(meta['bestiary'])}/{len(MONSTERS)})",
             "bestiary"),
            ("RECORDS", "records"),
            ("JOURNAL", "journal"),
            ("PARAMETRES", "settings"),
            ("COMMENT JOUER", "help"),
            ("QUITTER", "quit"),
        ])
        action = draw_action_menu(
            screen, clock, "CHOISIS TON AVENTURE",
            (f"Record {profile['best_score']} points  |  "
             f"Etage max {profile['best_floor']}  |  "
             f"{meta['shards']} fragments"),
            options
        )
        if action == "help":
            if not show_graphical_help(screen, clock):
                return "quit"
        elif action == "generator":
            if graphical_maze_generator(screen, clock, 20, 15):
                return "quit"
        elif action == "meta":
            if show_meta_progression_menu(screen, clock, meta):
                return "quit"
        elif action == "bestiary":
            if not show_graphical_bestiary(
                    screen, clock, meta["bestiary"]):
                return "quit"
        elif action == "nightmare_locked":
            if not show_graphical_page(
                    screen, clock, "MODE CAUCHEMAR VERROUILLE",
                    ["Termine le mode histoire pour debloquer",
                     "les ennemis et donjons cauchemardesques."]):
                return "quit"
        elif action == "records":
            if not show_graphical_page(
                screen, clock, "RECORDS LOCAUX",
                [f"Meilleur score: {profile['best_score']}",
                 f"Etage le plus profond: {profile['best_floor']}",
                 "Les records sont conserves sur cet appareil."]
            ):
                return "quit"
        elif action == "journal":
            history = load_run_history()
            if not show_graphical_page(
                screen, clock, "JOURNAL DE LA DERNIERE RUN",
                history or ["Aucune run archivee pour le moment."]
            ):
                return "quit"
        elif action == "settings":
            if show_graphical_settings(screen, clock, settings):
                return "quit"
        elif action in (*MODES, "continue"):
            slot = choose_graphical_save_slot(screen, clock, action)
            if slot == "quit":
                return "quit"
            if slot is not None:
                return f"{action}:{slot}"
        else:
            return action
        if pygame.get_init() and not pygame.display.get_init():
            return "quit"
