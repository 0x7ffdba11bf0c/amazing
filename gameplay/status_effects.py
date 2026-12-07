"""Short-lived combat effects with deterministic turn processing."""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from content.registry import ContentValidationError, load_json_registry


@dataclass(frozen=True)
class StatusDefinition:
    key: str
    name: str
    default_turns: int
    damage_per_turn: int
    blocks_action: bool


STATUS_FIELDS = (
    "key", "name", "default_turns", "damage_per_turn", "blocks_action",
)
STATUS_TYPES = {
    "key": str,
    "name": str,
    "default_turns": int,
    "damage_per_turn": int,
    "blocks_action": bool,
}
STATUS_DATA = load_json_registry(
    Path(__file__).resolve().parents[1]
    / "content" / "status_effects.json",
    STATUS_FIELDS,
    field_types=STATUS_TYPES,
)
STATUS_DEFINITIONS = {
    str(item["key"]): StatusDefinition(
        str(item["key"]), str(item["name"]), int(item["default_turns"]),
        int(item["damage_per_turn"]), bool(item["blocks_action"])
    )
    for item in STATUS_DATA
}
for definition in STATUS_DEFINITIONS.values():
    if (not definition.name or definition.default_turns < 1
            or definition.damage_per_turn < 0):
        raise ContentValidationError(
            f"Invalid status effect definition: {definition.key}"
        )


@dataclass(frozen=True)
class StatusEffect:
    key: str
    name: str
    turns_remaining: int
    damage_per_turn: int = 0
    blocks_action: bool = False


def create_status_effect(
        key: str, turns: Optional[int] = None,
        damage_per_turn: Optional[int] = None) -> StatusEffect:
    """Create a runtime status instance from validated content data."""
    try:
        definition = STATUS_DEFINITIONS[key]
    except KeyError as error:
        raise ValueError(f"Unknown status effect: {key}") from error
    turns_remaining = definition.default_turns if turns is None else turns
    damage = (
        definition.damage_per_turn
        if damage_per_turn is None else damage_per_turn
    )
    if (type(turns_remaining) is not int or turns_remaining < 1
            or type(damage) is not int or damage < 0):
        raise ValueError("Status effect duration and damage are invalid")
    return StatusEffect(
        key, definition.name, turns_remaining, damage,
        definition.blocks_action
    )


def apply_status_effect(
        active: dict[str, StatusEffect], effect: StatusEffect
        ) -> dict[str, StatusEffect]:
    """Apply or refresh an effect without mutating the caller's mapping."""
    if (not effect.key or effect.turns_remaining < 1
            or effect.damage_per_turn < 0):
        raise ValueError("Status effect values are invalid")
    updated = dict(active)
    previous = updated.get(effect.key)
    if previous is not None:
        effect = StatusEffect(
            effect.key,
            effect.name,
            max(previous.turns_remaining, effect.turns_remaining),
            max(previous.damage_per_turn, effect.damage_per_turn),
            previous.blocks_action or effect.blocks_action,
        )
    updated[effect.key] = effect
    return updated


def tick_status_effects(
        active: dict[str, StatusEffect], health: int
        ) -> tuple[int, dict[str, StatusEffect], list[str]]:
    """Apply one turn of damage and return remaining effects and log events."""
    if type(health) is not int or health < 0:
        raise ValueError("Health must be a non-negative integer")
    remaining: dict[str, StatusEffect] = {}
    events: list[str] = []
    for key, effect in active.items():
        if (key != effect.key or effect.turns_remaining < 1
                or effect.damage_per_turn < 0):
            raise ValueError("Active status effect is invalid")
        if effect.damage_per_turn:
            health = max(0, health - effect.damage_per_turn)
            events.append(
                f"{effect.name}: -{effect.damage_per_turn} PV."
            )
        if effect.turns_remaining > 1:
            remaining[key] = StatusEffect(
                effect.key, effect.name,
                effect.turns_remaining - 1, effect.damage_per_turn,
                effect.blocks_action
            )
    return health, remaining, events


def consume_action_block(
        active: dict[str, StatusEffect]
        ) -> tuple[dict[str, StatusEffect], bool, list[str]]:
    """Consume turn-blocking effects after they prevent one enemy action."""
    remaining = {
        key: effect for key, effect in active.items()
        if not effect.blocks_action
    }
    blocked = len(remaining) != len(active)
    events = ["Etourdi: l'ennemi perd son tour."] if blocked else []
    return remaining, blocked, events
