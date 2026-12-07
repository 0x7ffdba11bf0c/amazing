"""Graphical treasure, inventory and shop popups."""

from __future__ import annotations

from ui.application import GAME_UI, pygame
import random
import time
from typing import Any, Optional
from inventory.inventory import Inventory
from inventory.items import EquipmentItem, equipment_effect_label
from gameplay.loot import (
    ShopOffer,
    buy_shop_offer,
    roll_shop_offers,
    shop_refresh_cost,
    shop_offer_status,
)
from gameplay.progression import PROGRESSION_CONFIG
from ui.screens.common import (
    handle_window_resize,
    match_background_size,
)


def graphical_treasure_popup(
        screen: Any, clock: Any, title: str, message: list[str],
        options: list[str], escape_choice: int,
        opened: bool = False) -> Optional[int]:
    """Wait for a chest-popup choice by mouse or keyboard."""
    background = screen.copy()
    while True:
        background = match_background_size(screen, background)
        screen.blit(background, (0, 0))
        buttons = GAME_UI.draw_treasure_popup(
            screen, title, message, options, opened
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
            key = pygame.key.name(event.key).lower()
            if key == "escape":
                return escape_choice
            if key in ("return", "space"):
                return 0
            option_keys = tuple(
                str(index) for index in range(1, len(options) + 1)
            )
            if key in option_keys:
                return int(key) - 1
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for index, rect in enumerate(buttons):
                if rect.collidepoint(event.pos):
                    return index


def graphical_inventory_popup(
        screen: Any, potions: int, bombs: int, armor: int = 0,
        weapon_damage: int = 0, armor_name: str = "AUCUNE",
        weapon_name: str = "AUCUNE", credits: int = 0,
        backpack_items: Optional[list[EquipmentItem]] = None
        ) -> Optional[str]:
    """Open the inventory and return its selected management action."""
    items = backpack_items if backpack_items is not None else []
    background = screen.copy()
    selected_index = 0
    drag_kind = ""
    drag_index: Optional[int] = None
    drag_slot = ""
    drag_start: Optional[tuple[int, int]] = None
    drag_moved = False
    last_clicked_target = ""
    last_clicked_at = 0.0
    while True:
        background = match_background_size(screen, background)
        screen.blit(background, (0, 0))
        dragged_item = (
            items[drag_index]
            if drag_kind == "backpack"
            and drag_index is not None
            and 0 <= drag_index < len(items)
            else None
        )
        buttons = GAME_UI.draw_inventory_popup(
            screen, potions, bombs, armor, weapon_damage,
            armor_name, weapon_name,
            equipment_effect_label(armor_name),
            equipment_effect_label(weapon_name), credits,
            tuple(items), selected_index,
            dragged_item, drag_slot,
            pygame.mouse.get_pos() if drag_kind else None,
        )
        pygame.display.flip()
        event = pygame.event.wait()
        if event.type == pygame.QUIT:
            return None
        if handle_window_resize(event):
            background = match_background_size(screen, background)
            drag_kind = ""
            drag_index = None
            drag_slot = ""
            drag_start = None
            drag_moved = False
            continue
        if event.type == pygame.KEYDOWN:
            if getattr(event, "repeat", False):
                continue
            key = pygame.key.name(event.key).lower()
            if key in ("escape", "i", "2"):
                return "close"
            navigation = {
                "left": -1, "right": 1,
                "up": -8, "down": 8, "w": -8, "s": 8,
            }
            if key in navigation and items:
                selected_index = max(
                    0, min(len(items) - 1,
                           selected_index + navigation[key])
                )
                continue
            if key == "e" and items:
                return f"equip:{selected_index}"
            if key in ("delete", "d") and items:
                return f"discard:{selected_index}"
            if key in ("1", "return", "space") and potions > 0:
                return "potion"
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            drag_kind = ""
            drag_index = None
            drag_slot = ""
            drag_start = event.pos
            drag_moved = False
            for item_index, rect in GAME_UI._inventory_rows:
                if rect.collidepoint(event.pos) and item_index < len(items):
                    drag_kind = "backpack"
                    drag_index = item_index
                    selected_index = item_index
                    break
            else:
                for slot, rect in GAME_UI._inventory_equipment_slots:
                    equipped = (
                        armor > 0 and armor_name != "AUCUNE"
                        if slot == "armor" else
                        weapon_damage > 0 and weapon_name != "AUCUNE"
                    )
                    if rect.collidepoint(event.pos) and equipped:
                        drag_kind = "equipment"
                        drag_slot = slot
                        break
        elif event.type == pygame.MOUSEMOTION:
            if drag_start is not None:
                drag_moved = drag_moved or (
                    abs(event.pos[0] - drag_start[0]) > 5
                    or abs(event.pos[1] - drag_start[1]) > 5
                )
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if drag_kind:
                target_index = next(
                    (item_index for item_index, rect
                     in GAME_UI._inventory_rows
                     if rect.collidepoint(event.pos)),
                    None,
                )
                target_slot = next(
                    (slot for slot, rect
                     in GAME_UI._inventory_equipment_slots
                     if rect.collidepoint(event.pos)),
                    None,
                )
                if drag_moved:
                    if (drag_kind == "backpack"
                            and drag_index is not None
                            and drag_index < len(items)):
                        item = items[drag_index]
                        if target_slot == item.slot:
                            return f"equip:{drag_index}"
                        if target_index is not None and items:
                            target_index = min(
                                target_index, len(items) - 1
                            )
                            if target_index != drag_index:
                                return (
                                    f"move:{drag_index}:{target_index}"
                                )
                    elif (drag_kind == "equipment"
                          and target_index is not None
                          and len(items) < Inventory().backpack_capacity):
                        return f"unequip:{drag_slot}"
                elif drag_kind == "backpack" and drag_index is not None:
                    click_target = f"backpack:{drag_index}"
                    now = time.monotonic()
                    if (click_target == last_clicked_target
                            and now - last_clicked_at <= 0.35):
                        return f"equip:{drag_index}"
                    last_clicked_target = click_target
                    last_clicked_at = now
                elif drag_kind == "equipment":
                    click_target = f"equipment:{drag_slot}"
                    now = time.monotonic()
                    equipped = (
                        armor > 0 and armor_name != "AUCUNE"
                        if drag_slot == "armor" else
                        weapon_damage > 0 and weapon_name != "AUCUNE"
                    )
                    if (click_target == last_clicked_target
                            and now - last_clicked_at <= 0.35
                            and equipped
                            and len(items) < Inventory().backpack_capacity):
                        return f"unequip:{drag_slot}"
                    last_clicked_target = click_target
                    last_clicked_at = now
                drag_kind = ""
                drag_index = None
                drag_slot = ""
                drag_start = None
                drag_moved = False
                continue

            last_clicked_target = ""
            for index, rect in enumerate(buttons):
                if not rect.collidepoint(event.pos):
                    continue
                if index == 0 and potions > 0:
                    return "potion"
                if index == 1 and items:
                    return f"equip:{selected_index}"
                if index == 2 and items:
                    return f"discard:{selected_index}"
                if index == 3:
                    return "close"


def graphical_shop_popup(
        screen: Any, offers: tuple[ShopOffer, ShopOffer, ShopOffer],
        credits: int, potions: int, bombs: int,
        backpack_items: tuple[EquipmentItem, ...],
        sold_indices: set[int], merchant_type: str,
        refresh_cost: int, refresh_enabled: bool,
        background: Optional[Any] = None
        ) -> tuple[Optional[int], bool]:
    """Return one affordable offer index, or close/quit the shop."""
    if background is None:
        background = screen.copy()
    while True:
        background = match_background_size(screen, background)
        screen.blit(background, (0, 0))
        buttons = GAME_UI.draw_shop_popup(
            screen, offers, credits, potions, bombs,
            backpack_items, sold_indices, merchant_type,
            refresh_cost, refresh_enabled
        )
        pygame.display.flip()
        event = pygame.event.wait()
        if event.type == pygame.QUIT:
            return None, True
        if handle_window_resize(event):
            background = match_background_size(screen, background)
            continue
        if event.type == pygame.KEYDOWN:
            if getattr(event, "repeat", False):
                continue
            if event.key in (
                    pygame.K_ESCAPE, pygame.K_q, pygame.K_5):
                return None, False
            if event.key == pygame.K_4 and refresh_enabled:
                return -1, False
            if pygame.K_1 <= event.key <= pygame.K_3:
                index = event.key - pygame.K_1
                if shop_offer_status(
                        offers[index], credits, potions, bombs,
                        backpack_items, index in sold_indices) == "ACHETER":
                    return index, False
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for index, rect in enumerate(buttons):
                if not rect.collidepoint(event.pos):
                    continue
                if index == 3 and refresh_enabled:
                    return -1, False
                if index == 3:
                    continue
                if index == 4:
                    return None, False
                if shop_offer_status(
                        offers[index], credits, potions, bombs,
                        backpack_items, index in sold_indices) == "ACHETER":
                    return index, False


def graphical_shop(
        screen: Any, rng: random.Random, floor: int,
        credits: int, potions: int, bombs: int,
        backpack_items: list[EquipmentItem], merchant_type: str
        ) -> tuple[int, int, int, list[EquipmentItem], list[str], bool]:
    """Run a specialized shop visit with limited paid stock refreshes."""
    opening_credits = credits
    pricing_credits = max(2, opening_credits)
    offers = roll_shop_offers(rng, pricing_credits, floor, merchant_type)
    sold_indices: set[int] = set()
    purchases: list[str] = []
    background = screen.copy() if screen is not None else None
    refreshes_used = 0
    refresh_limit = int(PROGRESSION_CONFIG["shop_refreshes"])
    while True:
        refresh_cost = shop_refresh_cost(floor, refreshes_used)
        refresh_enabled = (
            refreshes_used < refresh_limit and credits >= refresh_cost
        )
        selected, should_quit = graphical_shop_popup(
            screen, offers, credits, potions, bombs,
            tuple(backpack_items), sold_indices, merchant_type,
            refresh_cost, refresh_enabled, background
        )
        if should_quit:
            return (
                credits, potions, bombs, backpack_items, purchases, True
            )
        if selected is None:
            return (
                credits, potions, bombs, backpack_items, purchases, False
            )
        if selected == -1:
            credits -= refresh_cost
            refreshes_used += 1
            offers = roll_shop_offers(
                rng, pricing_credits, floor, merchant_type
            )
            sold_indices.clear()
            continue
        purchase = buy_shop_offer(
            offers[selected], credits, potions, bombs,
            tuple(backpack_items)
        )
        credits = purchase.credits
        potions = purchase.potions
        bombs = purchase.bombs
        backpack_items = list(purchase.backpack_items)
        sold_indices.add(selected)
        purchases.append(offers[selected].name)
