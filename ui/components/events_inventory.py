"""Reusable events inventory rendering components."""

from __future__ import annotations

from gameplay.loot import MERCHANT_TITLES, ShopOffer, shop_offer_status
from inventory.inventory import BACKPACK_CAPACITY
from inventory.items import EquipmentItem
from typing import Any, Optional
from ui.components.surfaces import SurfaceComponents
from ui.runtime import pygame
from ui.sprite_assets import (
    BOMB,
    CHEST_CLOSED,
    CHEST_OPEN,
    COIN,
    DARK_ALTAR,
    DARK_PANEL,
    DARK_SLOT_FRAME,
    DUNGEON_EVENT_SPRITES,
    POTION,
    RING,
    SWORD,
    SpriteSpec,
    equipment_sprite,
)
from ui.themes import OVERLAYS, PALETTE, UI_TOKENS
import math
import textwrap


class EventInventoryComponents(SurfaceComponents):
    def draw_event_scene(
            self, screen: Any, background: Any, event_key: str,
            title: str, description: str,
            options: list[tuple[str, str]], delta: float,
            selected_index: int = 0) -> list[Any]:
        """Render a sprite-led event scene and return its clickable choices."""
        width, height = screen.get_size()
        screen.blit(background, (0, 0))
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill(OVERLAYS["veil"])
        screen.blit(veil, (0, 0))
        self.draw_ambient(screen, delta)

        panel = pygame.Rect(24, 24, width - 48, height - 48)
        self.draw_panel(screen, panel, "battle")
        art_width = min(220, max(160, panel.width // 3))
        art_panel = pygame.Rect(
            panel.x + 18, panel.y + 18,
            art_width, panel.height - 36
        )
        self.draw_panel(screen, art_panel, "stone")

        art_center = (
            art_panel.centerx, art_panel.y + art_panel.height // 2 - 20
        )
        atmosphere = pygame.Surface(art_panel.size, pygame.SRCALPHA)
        center = (art_panel.width // 2, art_panel.height // 2 - 20)
        for radius, alpha in ((104, 13), (78, 16), (52, 18)):
            pygame.draw.circle(
                atmosphere, (*PALETTE["gold"], alpha), center, radius, 1
            )
        pygame.draw.ellipse(
            atmosphere, (*PALETTE["bronze"], 45),
            (
                art_panel.width // 2 - 74,
                art_panel.height - 138,
                148, 42,
            ),
            1,
        )
        pygame.draw.arc(
            atmosphere, (*PALETTE["mystic"], 40),
            (
                art_panel.width // 2 - 53,
                art_panel.height - 131,
                106, 28,
            ),
            math.pi, math.tau, 1,
        )
        screen.blit(atmosphere, art_panel.topleft)
        self.draw_asset_frame(screen, art_panel, DARK_PANEL, 12)

        sprite_key = event_key.partition(":")[2] or event_key
        if sprite_key.startswith("secret_"):
            sprite_key = sprite_key[len("secret_"):]
        sprite = DUNGEON_EVENT_SPRITES.get(
            sprite_key,
            DUNGEON_EVENT_SPRITES.get(
                sprite_key.rsplit("_", 1)[-1], DARK_ALTAR
            ),
        )
        self.blit_sprite(
            screen, sprite, art_center,
            min(art_panel.width - 30, art_panel.height - 80)
        )
        event_caption = (
            "DECOUVERTE CACHEE" if event_key.startswith("secret_") else
            "RENCONTRE DU DONJON"
        )
        self.text(
            screen, event_caption,
            (art_panel.x + 18, art_panel.bottom - 42),
            9, PALETTE["gold"], True
        )

        content_x = art_panel.right + 30
        content_width = panel.right - content_x - 22
        self.text(
            screen, "CHRONIQUE DU DONJON",
            (content_x, panel.y + 30), 10, PALETTE["bronze"], True
        )
        title_lines = textwrap.wrap(
            title.upper(), width=max(16, content_width // 13)
        ) or [title.upper()]
        title_y = panel.y + 54
        for line in title_lines[:3]:
            self.text(
                screen, line, (content_x, title_y), 23,
                PALETTE["ivory"], True, True
            )
            title_y += 30

        choice_height = 54
        choice_gap = 9
        total_choices_height = (
            len(options) * choice_height
            + max(0, len(options) - 1) * choice_gap
        )
        choices_top = panel.bottom - 26 - total_choices_height
        self.text(
            screen, "QUE FAITES-VOUS ?",
            (content_x, choices_top - 25), 9, PALETTE["bronze"], True
        )
        description_y = title_y + 12
        description_width = max(28, content_width // 8)
        description_lines = textwrap.wrap(
            description, width=description_width
        ) or [""]
        line_height = 19
        available_lines = max(
            1, (choices_top - description_y - 20) // line_height
        )
        for index, line in enumerate(description_lines[:available_lines]):
            self.text(
                screen, line, (content_x, description_y + index * line_height),
                13, PALETTE["ivory"]
            )

        buttons = []
        button_width = content_width
        for index, (label, _) in enumerate(options):
            rect = pygame.Rect(
                content_x,
                choices_top + index * (choice_height + choice_gap),
                button_width, choice_height
            )
            hovered = rect.collidepoint(pygame.mouse.get_pos())
            self.draw_button(
                screen, rect, label, hovered, compact=True,
                active=hovered or index == selected_index
            )
            buttons.append(rect)
        return buttons

    def draw_treasure_popup(self, screen: Any, title: str,
                            message: list[str], options: list[str],
                            opened: bool = False) -> list[Any]:
        """Draw an ornate, mouse-ready chest dialog over the current scene."""
        width, height = screen.get_size()
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill(OVERLAYS["veil"])
        screen.blit(veil, (0, 0))

        panel = pygame.Rect(
            width // 2 - 300, height // 2 - 190, 600, 380
        )
        self.draw_panel(screen, panel, "parchment")
        chest_x = panel.x + 48
        chest_y = panel.y + 142
        pygame.draw.ellipse(
            screen, PALETTE["shadow"],
            pygame.Rect(chest_x - 8, chest_y + 88, 150, 22)
        )
        self.sprites.draw(
            screen, CHEST_OPEN if opened else CHEST_CLOSED,
            (chest_x + 66, chest_y + 45), (116, 116)
        )

        self.text(
            screen, title, (panel.x + 218, panel.y + 46), 23,
            PALETTE["gold"], True, True
        )
        for index, line in enumerate(message):
            self.text(
                screen, line, (panel.x + 218, panel.y + 98 + index * 28),
                13, PALETTE["ivory"]
            )

        button_width = 220 if len(options) > 1 else 260
        button_gap = 16
        total_width = len(options) * button_width + (
            len(options) - 1
        ) * button_gap
        button_x = panel.centerx - total_width // 2
        button_y = panel.bottom - 76
        mouse = pygame.mouse.get_pos()
        buttons = []
        for index, label in enumerate(options):
            rect = pygame.Rect(
                button_x + index * (button_width + button_gap),
                button_y, button_width, 50
            )
            buttons.append(rect)
            self.draw_button(
                screen, rect, label, rect.collidepoint(mouse), index + 1,
            )
        return buttons

    @staticmethod
    def _inventory_icon(slot: str, name: str = "") -> SpriteSpec:
        return equipment_sprite(slot, name)

    def draw_inventory_popup(
            self, screen: Any, potions: int, bombs: int, armor: int = 0,
            weapon_damage: int = 0, armor_name: str = "AUCUNE",
            weapon_name: str = "AUCUNE", armor_trait: str = "",
            weapon_trait: str = "", credits: int = 0,
            backpack_items: tuple[EquipmentItem, ...] = (),
            selected_index: int = 0,
            dragged_item: Optional[EquipmentItem] = None,
            dragged_slot: str = "",
            mouse_position: Optional[tuple[int, int]] = None) -> list[Any]:
        """Draw a pixel-art equipment sheet with a 24-slot backpack grid."""
        width, height = screen.get_size()
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill(OVERLAYS["veil"])
        screen.blit(veil, (0, 0))

        panel_width = min(760, width - 32)
        panel_height = min(600, height - 32)
        panel = pygame.Rect(
            (width - panel_width) // 2,
            (height - panel_height) // 2,
            panel_width, panel_height
        )
        self.draw_panel(screen, panel, "battle")
        self.text(
            screen, "SAC DU VOYAGEUR",
            (panel.x + 22, panel.y + 18),
            23, PALETTE["gold"], True, True
        )

        resource_labels = (
            (POTION, f"POTIONS  x{potions}", PALETTE["ivory"]),
            (BOMB, f"BOMBES  x{bombs}", PALETTE["ivory"]),
            (COIN, f"CREDITS  {credits}", PALETTE["gold"]),
        )
        resource_width = 134
        resource_gap = 8
        resource_x = panel.right - 20 - (
            resource_width * len(resource_labels)
            + resource_gap * (len(resource_labels) - 1)
        )
        for index, (sprite, label, accent) in enumerate(resource_labels):
            rect = pygame.Rect(
                resource_x + index * (resource_width + resource_gap),
                panel.y + 15, resource_width, 38
            )
            pygame.draw.rect(screen, PALETTE["charcoal"], rect)
            pygame.draw.rect(
                screen, PALETTE["bronze"], rect, UI_TOKENS.border_thin
            )
            self.sprites.draw(
                screen, sprite, (rect.x + 19, rect.centery), (24, 24)
            )
            self.text(
                screen, label,
                (rect.x + 37, rect.y + 13), 9, accent, True
            )

        equipment_panel = pygame.Rect(
            panel.x + 18, panel.y + 70, 220, 366
        )
        backpack_panel = pygame.Rect(
            equipment_panel.right + 10, equipment_panel.y,
            panel.right - equipment_panel.right - 28,
            equipment_panel.height
        )
        self.draw_panel(screen, equipment_panel, "battle")
        self.draw_panel(screen, backpack_panel, "battle")
        self.text(
            screen, "EQUIPEMENT",
            (equipment_panel.x + 15, equipment_panel.y + 13),
            12, PALETTE["gold"], True
        )

        self._inventory_equipment_slots = []
        mouse = pygame.mouse.get_pos()
        equipment_data = (
            ("armor", "ARMURE", armor_name, armor, armor_trait,
             PALETTE["bronze"]),
            ("weapon", "ARME", weapon_name, weapon_damage, weapon_trait,
             PALETTE["gold"]),
        )
        for index, (
                slot, label, name, stat_value, trait, accent
        ) in enumerate(equipment_data):
            rect = pygame.Rect(
                equipment_panel.x + 12,
                equipment_panel.y + 42 + index * 138,
                equipment_panel.width - 24, 122
            )
            self._inventory_equipment_slots.append((slot, rect))
            matching_drag = (
                dragged_item is not None and dragged_item.slot == slot
            )
            hovered = rect.collidepoint(mouse)
            border = (
                PALETTE["gold"] if matching_drag or hovered else accent
            )
            self.draw_panel(screen, rect, "relic")
            pygame.draw.rect(
                screen, border,
                rect, UI_TOKENS.border_strong if hovered
                else UI_TOKENS.border_thin
            )
            self.text(
                screen, label, (rect.x + 9, rect.y + 8),
                9, accent, True
            )
            self.sprites.draw(
                screen, self._inventory_icon(slot, name),
                (rect.x + 40, rect.y + 62), (42, 42)
            )
            self.text(
                screen, name[:17], (rect.x + 77, rect.y + 31),
                10, PALETTE["ivory"] if name != "AUCUNE"
                else PALETTE["muted"], True
            )
            stat_label = (
                f"-{stat_value} degats"
                if slot == "armor" else f"+{stat_value} degats"
            )
            self.text(
                screen, stat_label, (rect.x + 77, rect.y + 52),
                9, accent, True
            )
            self.text(
                screen, (trait or "Emplacement libre")[:21],
                (rect.x + 77, rect.y + 72), 8, PALETTE["muted"]
            )

        self.text(
            screen,
            "Double-clic equipe / retire. Glisse l'equipement "
            "pour l'echanger.",
            (equipment_panel.x + 12, equipment_panel.bottom - 26),
            8, PALETTE["ivory"]
        )

        self.text(
            screen,
            f"SAC A DOS  {len(backpack_items)}/{BACKPACK_CAPACITY}",
            (backpack_panel.x + 15, backpack_panel.y + 13),
            12, PALETTE["gold"], True
        )
        columns = 8
        slot_size = 48
        slot_gap = 6
        grid_width = columns * slot_size + (columns - 1) * slot_gap
        grid_x = backpack_panel.centerx - grid_width // 2
        grid_y = backpack_panel.y + 42
        self._inventory_rows = []
        for item_index in range(BACKPACK_CAPACITY):
            row_index, column = divmod(item_index, columns)
            rect = pygame.Rect(
                grid_x + column * (slot_size + slot_gap),
                grid_y + row_index * (slot_size + slot_gap),
                slot_size, slot_size
            )
            self._inventory_rows.append((item_index, rect))
            selected = item_index == selected_index
            item = (
                backpack_items[item_index]
                if item_index < len(backpack_items) else None
            )
            hovered = rect.collidepoint(mouse)
            border = (
                PALETTE.get(item.rarity.accent, PALETTE["bronze"])
                if item is not None else PALETTE["stone_light"]
            )
            if selected:
                border = PALETTE["gold"]
            pygame.draw.rect(
                screen, PALETTE["stone"] if hovered
                else PALETTE["void"], rect
            )
            self.draw_asset_frame(screen, rect, DARK_SLOT_FRAME, 8)
            if selected:
                pygame.draw.rect(screen, border, rect, 2)
            if item is not None:
                self.sprites.draw(
                    screen, self._inventory_icon(item.slot, item.name),
                    (rect.centerx, rect.centery - 2), (30, 30)
                )
                self.text(
                    screen, f"+{item.stat_value}",
                    (rect.right - 18, rect.bottom - 12),
                    7, PALETTE["ivory"], True
                )

        detail_y = grid_y + 3 * slot_size + 2 * slot_gap + 12
        pygame.draw.line(
            screen, PALETTE["bronze"],
            (backpack_panel.x + 14, detail_y),
            (backpack_panel.right - 14, detail_y), 1
        )
        selected_item = (
            backpack_items[selected_index]
            if 0 <= selected_index < len(backpack_items) else None
        )
        if selected_item is None:
            self.text(
                screen, "Selectionne une piece pour voir ses details.",
                (backpack_panel.x + 16, detail_y + 12),
                9, PALETTE["ivory"]
            )
            self.text(
                screen, "Glisser vers ARMURE ou ARME pour equiper.",
                (backpack_panel.x + 16, detail_y + 29),
                9, PALETTE["ivory"]
            )
        else:
            item_color = PALETTE.get(
                selected_item.rarity.accent, PALETTE["ivory"]
            )
            self.text(
                screen, selected_item.display_name[:38],
                (backpack_panel.x + 16, detail_y + 9),
                11, item_color, True
            )
            slot_label = (
                "ARMURE" if selected_item.slot == "armor" else "ARME"
            )
            self.text(
                screen,
                f"{slot_label}  +{selected_item.stat_value}  |  "
                f"{selected_item.effect_description}",
                (backpack_panel.x + 16, detail_y + 29),
                8, PALETTE["ivory"]
            )
            self.text(
                screen, "Double-clic ou E pour equiper  |  D pour jeter",
                (backpack_panel.x + 16, detail_y + 48),
                8, PALETTE["ivory"]
            )

        self.text(
            screen,
            "Glisser: deposer un objet sur un slot ou une autre case. "
            "Fleches: parcourir.",
            (panel.x + 22, panel.y + 455),
            9, PALETTE["ivory"]
        )
        button_width = 160
        button_gap = 8
        button_y = panel.bottom - 58
        start_x = panel.centerx - (
            button_width * 4 + button_gap * 3
        ) // 2
        button_labels = (
            "UTILISER POTION" if potions else "POTION EPUISEE",
            "EQUIPER OBJET",
            "JETER OBJET",
            "FERMER",
        )
        buttons = []
        for index, label in enumerate(button_labels):
            rect = pygame.Rect(
                start_x + index * (button_width + button_gap),
                button_y, button_width, 42
            )
            buttons.append(rect)
            self.draw_button(
                screen, rect, label, rect.collidepoint(mouse), index + 1,
                disabled=(
                    (index == 0 and potions == 0)
                    or (
                        index in (1, 2)
                        and not 0 <= selected_index < len(backpack_items)
                    )
                ),
            )

        if mouse_position is not None and (
                dragged_item is not None or dragged_slot):
            dragged_sprite = (
                self._inventory_icon(
                    dragged_item.slot, dragged_item.name
                )
                if dragged_item is not None
                else self._inventory_icon(dragged_slot)
            )
            ghost = pygame.Surface((42, 42), pygame.SRCALPHA)
            pygame.draw.rect(
                ghost, OVERLAYS["drag_ghost"], (0, 0, 42, 42)
            )
            pygame.draw.rect(
                ghost, (*PALETTE["gold"], 220), (0, 0, 42, 42),
                UI_TOKENS.border_strong
            )
            screen.blit(ghost, (mouse_position[0] - 21,
                                mouse_position[1] - 21))
            self.sprites.draw(
                screen, dragged_sprite, mouse_position, (30, 30)
            )
        return buttons

    def draw_shop_popup(
            self, screen: Any,
            offers: tuple[ShopOffer, ShopOffer, ShopOffer],
            credits: int, potions: int, bombs: int,
            backpack_items: tuple[EquipmentItem, ...],
            sold_indices: set[int], merchant_type: str = "traveler",
            refresh_cost: int = 0, refresh_enabled: bool = False
            ) -> list[Any]:
        """Render three priced offers and return their click targets."""
        width, height = screen.get_size()
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill(OVERLAYS["veil"])
        screen.blit(veil, (0, 0))

        panel_width = min(820, width - 40)
        panel_height = min(560, height - 48)
        panel = pygame.Rect(
            (width - panel_width) // 2, (height - panel_height) // 2,
            panel_width, panel_height
        )
        self.draw_panel(screen, panel, "parchment")
        self.text(
            screen, MERCHANT_TITLES[merchant_type],
            (panel.x + 28, panel.y + 22), 25, PALETTE["gold"], True, True
        )
        self.sprites.draw(
            screen, COIN, (panel.right - 174, panel.y + 42), (24, 24)
        )
        self.text(
            screen, f"{credits} CREDITS",
            (panel.right - 156, panel.y + 34), 13, PALETTE["gold"], True
        )
        self.text(
            screen,
            "Stock specialise | prix bases sur le solde a l'arrivee.",
            (panel.x + 30, panel.y + 57), 11, PALETTE["muted"]
        )

        gap = 12
        card_left = panel.x + 22
        card_top = panel.y + 92
        card_width = (panel.width - 44 - gap * 2) // 3
        card_height = panel.height - 164
        buttons: list[Any] = []
        mouse = pygame.mouse.get_pos()
        for index, offer in enumerate(offers):
            card = pygame.Rect(
                card_left + index * (card_width + gap),
                card_top, card_width, card_height
            )
            is_sold = index in sold_indices
            status = shop_offer_status(
                offer, credits, potions, bombs, backpack_items, is_sold
            )
            enabled = status == "ACHETER"
            card_accent = (
                PALETTE.get(
                    offer.equipment.rarity.accent, PALETTE["bronze"]
                )
                if offer.equipment is not None
                else PALETTE["bronze"]
            )
            if is_sold:
                card_accent = PALETTE["muted"]
            self.draw_panel(screen, card, "relic")
            if card.collidepoint(mouse) and not is_sold:
                pygame.draw.rect(
                    screen, card_accent, card, UI_TOKENS.border_strong
                )
            name_lines = textwrap.wrap(
                offer.name, width=max(16, card_width // 7)
            )[:2]
            for line_index, line in enumerate(name_lines):
                self.text(
                    screen, line,
                    (card.x + 12, card.y + 14 + line_index * 16),
                    12, PALETTE["muted"] if is_sold
                    else PALETTE["ivory"], True
                )
            if offer.key == "potion":
                icon = POTION
            elif offer.key == "bomb":
                icon = BOMB
            elif (offer.equipment is not None
                  and offer.equipment.slot == "weapon"):
                icon = SWORD
            elif offer.equipment is not None:
                icon = RING
            else:
                icon = COIN
            pygame.draw.circle(
                screen, PALETTE["charcoal"],
                (card.centerx, card.y + 72), 27
            )
            pygame.draw.circle(
                screen, card_accent,
                (card.centerx, card.y + 72), 27, UI_TOKENS.border_thin
            )
            self.sprites.draw(
                screen, icon, (card.centerx, card.y + 72), (42, 42)
            )
            description_lines = textwrap.wrap(
                offer.description, width=max(16, card_width // 8)
            )[:4]
            for line_index, line in enumerate(description_lines):
                self.text(
                    screen, line,
                    (card.x + 12, card.y + 112 + line_index * 17),
                    10, PALETTE["muted"] if is_sold else PALETTE["ivory"]
                )
            self.sprites.draw(
                screen, COIN, (card.x + 22, card.bottom - 88), (18, 18)
            )
            self.text(
                screen,
                f"{offer.price} CR  ({offer.price_percent}%)",
                (card.x + 38, card.bottom - 96),
                11, PALETTE["gold"], True
            )
            button = pygame.Rect(
                card.x + 10, card.bottom - 56, card.width - 20, 42
            )
            buttons.append(button)
            button_label = (
                "ACHETER" if enabled
                else f"MANQUE {offer.price - credits} CR"
                if status.startswith("MANQUE")
                else status
            )
            self.draw_button(
                screen, button, button_label,
                enabled and button.collidepoint(mouse),
                index + 1, disabled=not enabled
            )

        refresh_button = pygame.Rect(
            panel.x + 24, panel.bottom - 54, 208, 38
        )
        buttons.append(refresh_button)
        self.draw_button(
            screen, refresh_button,
            f"RAFRAICHIR {refresh_cost} CR",
            refresh_enabled and refresh_button.collidepoint(mouse), 4,
            disabled=not refresh_enabled
        )
        close_button = pygame.Rect(
            panel.right - 176, panel.bottom - 54, 152, 38
        )
        buttons.append(close_button)
        self.draw_button(
            screen, close_button, "PARTIR",
            close_button.collidepoint(mouse), 5
        )
        return buttons
