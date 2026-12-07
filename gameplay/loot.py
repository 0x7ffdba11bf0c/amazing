"""Reward profiles and small shop transactions for dungeon loot."""

import random
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from content.registry import ContentValidationError, load_json_registry
from gameplay.progression import PROGRESSION_CONFIG
from inventory.inventory import Inventory
from inventory.items import EquipmentItem, roll_equipment


@dataclass(frozen=True)
class ChestReward:
    key: str
    title: str
    credits: int
    potions: int
    experience: int
    gear_chance: float


@dataclass(frozen=True)
class ShopOffer:
    key: str
    name: str
    description: str
    price: int
    price_percent: int
    equipment: Optional[EquipmentItem] = None


@dataclass(frozen=True)
class ShopPurchase:
    credits: int
    potions: int
    bombs: int
    backpack_items: tuple[EquipmentItem, ...]


MERCHANT_TITLES = {
    "traveler": "BOUTIQUE DU VOYAGEUR",
    "blacksmith": "FORGE DU FORGERON",
    "alchemist": "ETAL DE L'ALCHIMISTE",
    "mysterious": "MARCHAND MYSTERIEUX",
    "artifact": "MARCHAND D'ARTEFACTS",
}


CHEST_FIELDS = (
    "key", "title", "threshold", "credits_min", "credits_max",
    "potions", "experience", "gear_chance",
)
CHEST_TYPES = {
    "key": str,
    "title": str,
    "threshold": float,
    "credits_min": int,
    "credits_max": int,
    "potions": int,
    "experience": int,
    "gear_chance": float,
}
CHEST_DATA = load_json_registry(
    Path(__file__).resolve().parents[1] / "content" / "chests.json",
    CHEST_FIELDS,
    field_types=CHEST_TYPES,
)
previous_threshold = 0.0
for profile in CHEST_DATA:
    threshold = profile["threshold"]
    credits_min = profile["credits_min"]
    credits_max = profile["credits_max"]
    potions = profile["potions"]
    experience = profile["experience"]
    gear_chance = profile["gear_chance"]
    if (not 0 < threshold <= 1
            or threshold <= previous_threshold
            or type(credits_min) is not int or credits_min < 0
            or type(credits_max) is not int
            or credits_max < credits_min
            or type(potions) is not int or potions < 0
            or type(experience) is not int or experience < 0
            or isinstance(gear_chance, bool)
            or not 0 <= gear_chance <= 1):
        raise ContentValidationError(
            f"Invalid chest profile: {profile['key']}"
        )
    previous_threshold = threshold
if not CHEST_DATA or CHEST_DATA[-1]["threshold"] != 1.0:
    raise ContentValidationError(
        "Chest profiles must end with a threshold of 1.0"
    )


def roll_chest_reward(rng: random.Random, floor: int) -> ChestReward:
    """Roll a supply, ancient or gilded chest with floor-scaled rewards."""
    if type(floor) is not int or floor < 1:
        raise ValueError("Loot floor must be a positive integer")
    tier = min(4, floor // 3)
    roll = rng.random()
    profile = next(
        item for item in CHEST_DATA
        if roll < item["threshold"]
    )
    credits = rng.randint(
        int(profile["credits_min"]) + tier,
        int(profile["credits_max"]) + tier,
    )
    return ChestReward(
        str(profile["key"]),
        str(profile["title"]),
        credits,
        int(profile["potions"]),
        int(profile["experience"]),
        float(profile["gear_chance"]),
    )


def buy_potion(
        credits: int, potions: int, price: int = 2,
        capacity: int = 5) -> tuple[int, int]:
    """Buy one potion, rejecting insufficient funds or a full stack."""
    if (type(credits) is not int or credits < 0
            or type(potions) is not int or potions < 0
            or type(price) is not int or price < 1
            or type(capacity) is not int or capacity < 1):
        raise ValueError("Shop transaction values are invalid")
    if credits < price:
        raise ValueError("Not enough credits to buy a potion")
    if potions >= capacity:
        raise ValueError("Potion inventory is full")
    return credits - price, potions + 1


def roll_shop_offers(
        rng: random.Random, credits: int, floor: int,
        specialization: str = "traveler"
        ) -> tuple[ShopOffer, ShopOffer, ShopOffer]:
    """Create three themed, fixed-price offers for a specialized merchant."""
    if type(credits) is not int or credits < 2:
        raise ValueError("At least two credits are required to open the shop")
    if type(floor) is not int or floor < 1:
        raise ValueError("Shop floor must be a positive integer")
    if specialization not in MERCHANT_TITLES:
        raise ValueError("Unknown merchant specialization")
    percentages = [rng.randint(30, 70) for _ in range(3)]
    minimum_price = (credits * 30 + 99) // 100
    maximum_price = credits * 70 // 100
    prices = [
        min(
            maximum_price,
            max(
                minimum_price,
                (credits * percentage + 50) // 100
            )
        )
        for percentage in percentages
    ]
    if rng.random() >= 0.05 and sum(prices) <= credits:
        adjustable = [
            index for index, price in enumerate(prices)
            if price < maximum_price
        ]
        if adjustable:
            prices[rng.choice(adjustable)] += 1
    percentages = [
        (price * 100 + credits // 2) // credits
        for price in prices
    ]
    stock: tuple[
        tuple[str, str, str, Optional[EquipmentItem]], ...
    ]
    if specialization == "alchemist":
        stock = (
            ("potion", "Potion de soin", "+1 potion de soin.", None),
            ("potion", "Elixir de soin", "+1 potion de soin.", None),
            ("bomb", "Bombe runique", "+1 bombe runique.", None),
        )
    elif specialization == "blacksmith":
        stock = tuple(
            _equipment_offer(rng, floor, slot)
            for slot in ("weapon", "armor", None)
        )
    elif specialization == "artifact":
        stock = (
            _equipment_offer(rng, floor + 2, None),
            _equipment_offer(rng, floor + 2, None),
            ("bomb", "Bombe runique", "+1 bombe runique.", None),
        )
    elif specialization == "mysterious":
        mystery_stock = (
            ("potion", "Elixir voilé", "+1 potion de soin.", None),
            ("bomb", "Bombe scellee", "+1 bombe runique.", None),
            _equipment_offer(rng, floor + 1, None),
        )
        stock = tuple(
            rng.choice(mystery_stock) for _ in range(3)
        )
    else:
        stock = (
            ("potion", "Potion de soin", "+1 potion de soin.", None),
            ("bomb", "Bombe runique", "+1 bombe runique.", None),
            _equipment_offer(rng, floor, None),
        )

    def create_offer(index: int) -> ShopOffer:
        key, name, description, equipment = stock[index]
        return ShopOffer(
            key, name, description, prices[index], percentages[index],
            equipment
        )

    return create_offer(0), create_offer(1), create_offer(2)


def _equipment_offer(
        rng: random.Random, floor: int, slot: Optional[str]
        ) -> tuple[str, str, str, Optional[EquipmentItem]]:
    gear = roll_equipment(rng, floor, slot)
    gear_slot = "ARMURE" if gear.slot == "armor" else "ARME"
    return (
        "equipment", gear.display_name,
        f"{gear_slot} +{gear.stat_value} | {gear.effect_description}",
        gear,
    )


def roll_merchant_type(rng: random.Random, floor: int) -> str:
    """Choose a merchant; rare specialists appear more often deeper down."""
    if type(floor) is not int or floor < 1:
        raise ValueError("Merchant floor must be a positive integer")
    merchant_types = ["traveler", "alchemist", "blacksmith"]
    weights = [6, 2, 2]
    if floor >= 2:
        merchant_types.append("mysterious")
        weights.append(1)
    if floor >= 3:
        merchant_types.append("artifact")
        weights.append(min(3, 1 + floor // 5))
    return rng.choices(merchant_types, weights=weights, k=1)[0]


def shop_refresh_cost(floor: int, refreshes_used: int) -> int:
    """Return the increasing, floor-scaled price for refreshing shop stock."""
    if (type(floor) is not int or floor < 1
            or type(refreshes_used) is not int or refreshes_used < 0):
        raise ValueError("Shop refresh values are invalid")
    return (
        int(PROGRESSION_CONFIG["shop_refresh_base_cost"])
        + floor - 1
        + refreshes_used
        * int(PROGRESSION_CONFIG["shop_refresh_base_cost"])
    )


def shop_offer_status(
        offer: ShopOffer, credits: int, potions: int, bombs: int,
        backpack_items: tuple[EquipmentItem, ...],
        sold: bool = False) -> str:
    """Explain whether an offer can be purchased with current resources."""
    if not isinstance(offer, ShopOffer):
        raise ValueError("Shop offer is invalid")
    inventory = Inventory(
        potions=potions,
        bombs=bombs,
        credits=credits,
        backpack_items=backpack_items,
    )
    if (type(offer.price) is not int or offer.price < 1
            or type(offer.price_percent) is not int
            or not 30 <= offer.price_percent <= 70
            or type(sold) is not bool):
        raise ValueError("Shop offer pricing is invalid")
    if sold:
        return "VENDU"
    if credits < offer.price:
        return f"MANQUE {offer.price - credits} CREDITS"
    if offer.key == "potion" and potions >= inventory.capacity:
        return "POTIONS AU MAX"
    if offer.key == "bomb" and bombs >= inventory.capacity:
        return "BOMBES AU MAX"
    if offer.key == "equipment":
        if offer.equipment is None:
            raise ValueError("Equipment offer has no item")
        if len(backpack_items) >= inventory.backpack_capacity:
            return "SAC PLEIN"
    elif offer.key not in ("potion", "bomb"):
        raise ValueError(f"Unknown shop offer: {offer.key}")
    return "ACHETER"


def buy_shop_offer(
        offer: ShopOffer, credits: int, potions: int, bombs: int,
        backpack_items: tuple[EquipmentItem, ...]
        ) -> ShopPurchase:
    """Apply one valid shop purchase and return the updated inventory."""
    status = shop_offer_status(
        offer, credits, potions, bombs, backpack_items
    )
    if status != "ACHETER":
        raise ValueError(status)
    if offer.key == "potion":
        updated_credits, updated_potions = buy_potion(
            credits, potions, offer.price
        )
        return ShopPurchase(
            updated_credits, updated_potions, bombs, backpack_items
        )
    if offer.key == "bomb":
        return ShopPurchase(
            credits - offer.price, potions, bombs + 1, backpack_items
        )
    if offer.equipment is None:
        raise ValueError("Equipment offer has no item")
    updated_items = Inventory(
        backpack_items=backpack_items
    ).add_item(offer.equipment).backpack_items
    return ShopPurchase(
        credits - offer.price, potions, bombs, updated_items
    )
