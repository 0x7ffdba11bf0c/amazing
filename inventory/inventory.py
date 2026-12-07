"""Stacked consumables with bounded gains and explicit use errors."""

from dataclasses import dataclass

from inventory.items import EquipmentItem

BACKPACK_CAPACITY = 24


@dataclass(frozen=True)
class Inventory:
    potions: int = 0
    bombs: int = 0
    capacity: int = 5
    credits: int = 0
    backpack_items: tuple[EquipmentItem, ...] = ()
    backpack_capacity: int = BACKPACK_CAPACITY

    def __post_init__(self) -> None:
        if (type(self.potions) is not int or self.potions < 0
                or type(self.bombs) is not int or self.bombs < 0
                or type(self.capacity) is not int or self.capacity < 1
                or type(self.credits) is not int or self.credits < 0
                or type(self.backpack_capacity) is not int
                or self.backpack_capacity < 1
                or not isinstance(self.backpack_items, tuple)
                or len(self.backpack_items) > self.backpack_capacity
                or not all(isinstance(item, EquipmentItem)
                           for item in self.backpack_items)):
            raise ValueError("Inventory counts and capacity are invalid")

    def add_potions(self, amount: int = 1) -> "Inventory":
        """Return a copy with potions added up to the stack capacity."""
        if type(amount) is not int or amount < 0:
            raise ValueError("Potion amount must be non-negative")
        return Inventory(
            min(self.capacity, self.potions + amount),
            self.bombs,
            self.capacity,
            self.credits,
            self.backpack_items,
            self.backpack_capacity,
        )

    def add_bombs(self, amount: int = 1) -> "Inventory":
        """Return a copy with bombs added up to the stack capacity."""
        if type(amount) is not int or amount < 0:
            raise ValueError("Bomb amount must be non-negative")
        return Inventory(
            self.potions,
            min(self.capacity, self.bombs + amount),
            self.capacity,
            self.credits,
            self.backpack_items,
            self.backpack_capacity,
        )

    def consume_potion(self) -> "Inventory":
        """Consume one potion or raise when the stack is empty."""
        if self.potions == 0:
            raise ValueError("No potions are available")
        return Inventory(
            self.potions - 1, self.bombs, self.capacity, self.credits,
            self.backpack_items, self.backpack_capacity
        )

    def consume_bomb(self) -> "Inventory":
        """Consume one bomb or raise when the stack is empty."""
        if self.bombs == 0:
            raise ValueError("No bombs are available")
        return Inventory(
            self.potions, self.bombs - 1, self.capacity, self.credits,
            self.backpack_items, self.backpack_capacity
        )

    def add_credits(self, amount: int) -> "Inventory":
        """Return a copy with currency deposited in the backpack."""
        if type(amount) is not int or amount < 0:
            raise ValueError("Credit amount must be non-negative")
        return Inventory(
            self.potions, self.bombs, self.capacity,
            self.credits + amount, self.backpack_items,
            self.backpack_capacity
        )

    def spend_credits(self, amount: int) -> "Inventory":
        """Return a copy after a valid currency withdrawal."""
        if type(amount) is not int or amount < 0 or amount > self.credits:
            raise ValueError("Not enough credits in the backpack")
        return Inventory(
            self.potions, self.bombs, self.capacity,
            self.credits - amount, self.backpack_items,
            self.backpack_capacity
        )

    def add_item(self, item: EquipmentItem) -> "Inventory":
        """Store one equipment item or reject a full backpack."""
        if not isinstance(item, EquipmentItem):
            raise ValueError("Only equipment items can be stored")
        if len(self.backpack_items) >= self.backpack_capacity:
            raise ValueError("Backpack is full")
        return Inventory(
            self.potions, self.bombs, self.capacity, self.credits,
            self.backpack_items + (item,), self.backpack_capacity
        )

    def remove_item(self, index: int) -> tuple[EquipmentItem, "Inventory"]:
        """Remove and return a backpack item by its visible list position."""
        if type(index) is not int or not 0 <= index < len(self.backpack_items):
            raise ValueError("Backpack item index is invalid")
        item = self.backpack_items[index]
        items = (
            self.backpack_items[:index] + self.backpack_items[index + 1:]
        )
        return item, Inventory(
            self.potions, self.bombs, self.capacity, self.credits,
            items, self.backpack_capacity
        )
