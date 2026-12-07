"""Deterministic narrative event placement for generated floors."""

import random
from dataclasses import dataclass
from pathlib import Path

from content.registry import ContentValidationError, load_json_registry
from dungeon.biomes import (
    BIOMES_BY_KEY,
    Biome,
    biome_for_floor,
    derive_subseed,
)
from dungeon.rooms import Cell, WALLS


@dataclass(frozen=True)
class DungeonEvent:
    key: str
    title: str
    description: str
    position: Cell


@dataclass(frozen=True)
class EventReward:
    health: int = 0
    credits: int = 0
    experience: int = 0
    potions: int = 0
    bombs: int = 0
    reveal_path: bool = False
    reveal_area: bool = False


@dataclass(frozen=True)
class EventPenalty:
    health: int = 0
    credits: int = 0
    potions: int = 0
    bombs: int = 0


EVENT_FIELDS = ("key", "title", "description", "reward", "penalty")
EVENT_TYPES = {
    "key": str,
    "title": str,
    "description": str,
    "reward": dict,
    "penalty": dict,
    "biome": str,
}
CONTENT_ROOT = Path(__file__).resolve().parents[1] / "content"
EVENT_DATA = tuple(
    definition
    for filename in ("events.json", "glasswake_events.json")
    for definition in load_json_registry(
        CONTENT_ROOT / filename,
        EVENT_FIELDS,
        field_types=EVENT_TYPES,
    )
)
if len({event["key"] for event in EVENT_DATA}) != len(EVENT_DATA):
    raise ContentValidationError("Dungeon event keys must be globally unique")
EVENTS: tuple[dict[str, object], ...] = tuple(EVENT_DATA)
EVENT_REWARD_LIMITS = {
    "health": 2,
    "credits": 4,
    "experience": 12,
    "potions": 1,
    "bombs": 1,
}
EVENT_PENALTY_LIMITS = {
    "health": 1,
    "credits": 1,
    "potions": 1,
    "bombs": 1,
}
for event in EVENTS:
    if (not event["title"] or not event["description"]):
        raise ContentValidationError(
            f"Invalid event text: {event['key']}"
        )
    event_biome = event.get("biome")
    if event_biome is not None and event_biome not in BIOMES_BY_KEY:
        raise ContentValidationError(
            f"{event['key']}: unknown event biome {event_biome}"
        )
    for label, limits in (
            ("reward", EVENT_REWARD_LIMITS),
            ("penalty", EVENT_PENALTY_LIMITS)):
        effect = event[label]
        if not isinstance(effect, dict):
            raise ContentValidationError(
                f"Invalid event {label}: {event['key']}"
            )
        for field, maximum in limits.items():
            value = effect.get(field)
            if (type(value) is not int or value < 0 or value > maximum):
                raise ContentValidationError(
                    f"{event['key']}: {label} {field} must be between "
                    f"0 and {maximum}"
                )
    reward = event["reward"]
    if (not isinstance(reward, dict)
            or any(
                type(reward.get(field, False)) is not bool
                for field in ("reveal_path", "reveal_area")
            )):
        raise ContentValidationError(
            f"{event['key']}: map reveal rewards must be booleans"
        )


def dungeon_feature_id(kind: str, floor: int, position: Cell) -> str:
    """Build a stable current-floor key for save-backed feature choices."""
    if not kind or type(floor) is not int or floor < 1:
        raise ValueError("Dungeon feature identity is invalid")
    if (len(position) != 2
            or any(type(coordinate) is not int for coordinate in position)):
        raise ValueError("Dungeon feature position is invalid")
    return f"{kind}:{floor}:{position[0]}:{position[1]}"


def resolve_event_reward(event_key: str, accepted: bool) -> EventReward:
    """Resolve the small, explicit reward attached to a narrative event."""
    if type(accepted) is not bool:
        raise ValueError("Event choice must be a boolean")
    event = next(
        (item for item in EVENTS if item["key"] == event_key),
        None,
    )
    if event is None:
        raise ValueError(f"Unknown dungeon event: {event_key}")
    if not accepted:
        return EventReward()
    reward = event["reward"]
    if not isinstance(reward, dict):
        raise ContentValidationError(
            f"Invalid event reward: {event_key}"
        )
    return EventReward(
        health=int(reward["health"]),
        credits=int(reward["credits"]),
        experience=int(reward["experience"]),
        potions=int(reward["potions"]),
        bombs=int(reward["bombs"]),
        reveal_path=bool(reward.get("reveal_path", False)),
        reveal_area=bool(reward.get("reveal_area", False)),
    )


def resolve_event_penalty(
        event_key: str, accepted: bool) -> EventPenalty:
    """Resolve the bounded cost of accepting a risky event."""
    if type(accepted) is not bool:
        raise ValueError("Event choice must be a boolean")
    event = next(
        (item for item in EVENTS if item["key"] == event_key),
        None,
    )
    if event is None:
        raise ValueError(f"Unknown dungeon event: {event_key}")
    if not accepted:
        return EventPenalty()
    penalty = event["penalty"]
    if not isinstance(penalty, dict):
        raise ContentValidationError(
            f"Invalid event penalty: {event_key}"
        )
    return EventPenalty(
        health=int(penalty["health"]),
        credits=int(penalty["credits"]),
        potions=int(penalty["potions"]),
        bombs=int(penalty["bombs"]),
    )


def event_accept_label(
        event_key: str, potions: int = 0, bombs: int = 0,
        capacity: int = 5, health: int | None = None,
        max_health: int | None = None, credits: int = 0) -> str:
    """Build a compact menu label that previews an event's real effects."""
    if (type(potions) is not int or potions < 0
            or type(bombs) is not int or bombs < 0
            or type(capacity) is not int or capacity < 1
            or potions > capacity or bombs > capacity
            or type(credits) is not int or credits < 0):
        raise ValueError("Event inventory is invalid")
    if ((health is None) != (max_health is None)
            or (health is not None and (
                type(health) is not int or type(max_health) is not int
                or max_health < 1 or not 0 <= health <= max_health
            ))):
        raise ValueError("Event health is invalid")
    reward = resolve_event_reward(event_key, True)
    penalty = resolve_event_penalty(event_key, True)
    if health is not None and max_health is not None:
        outcome = apply_event_effects(
            health, max_health, credits, potions, bombs,
            reward, penalty, capacity
        )
        changes = [
            (outcome[0] - health, "PV"),
            (outcome[1] - credits, "cr"),
            (outcome[2] - potions, "pot"),
            (outcome[3] - bombs, "bomb"),
            (reward.experience, "XP"),
        ]
    else:
        potion_gain = min(reward.potions, max(0, capacity - potions))
        bomb_gain = min(reward.bombs, max(0, capacity - bombs))
        credit_gain = (
            reward.credits + reward.potions - potion_gain
            + reward.bombs - bomb_gain
        )
        changes = [
            (reward.health, "PV"),
            (credit_gain, "cr"),
            (reward.experience, "XP"),
            (potion_gain, "pot"),
            (bomb_gain, "bomb"),
        ]
    bonuses = [
        f"+{amount} {label}"
        for amount, label in changes if amount > 0
    ]
    if reward.reveal_path:
        bonuses.append("CHEMIN DU BOSS")
    if reward.reveal_area:
        bonuses.append("SECTEUR REVELE")
    if health is not None and max_health is not None:
        maluses = [
            f"{amount} {label}"
            for amount, label in changes if amount < 0
        ]
    else:
        costs = [
            (penalty.health, "PV"),
            (penalty.credits, "cr"),
            (penalty.potions, "pot"),
            (penalty.bombs, "bomb"),
        ]
        maluses = [
            f"-{amount} {label}"
            for amount, label in costs if amount
        ]
    if not bonuses and not maluses:
        return "ACCEPTER"
    details = " ".join(bonuses)
    if maluses:
        losses = " ".join(maluses)
        details = f"{details} / {losses}" if details else losses
    return f"ACCEPTER ({details})"


def random_dungeon_event(
        rng: random.Random, biome: Biome | None = None
        ) -> dict[str, object]:
    """Choose a non-merchant narrative event for a hidden discovery."""
    event_options = [
        event for event in EVENTS
        if event["key"] != "traveler"
        and (event.get("biome") == biome.key if biome else
             "biome" not in event)
    ]
    if not event_options and biome is not None:
        event_options = [
            event for event in EVENTS
            if event["key"] != "traveler" and "biome" not in event
        ]
    narratives: dict[str, list[dict[str, object]]] = {}
    for event in event_options:
        narrative = str(event["description"])
        narratives.setdefault(narrative, []).append(event)
    if not narratives:
        raise ContentValidationError(
            "At least one non-merchant dungeon event is required"
        )
    variants = rng.choice(tuple(narratives.values()))
    event = rng.choice(variants)
    if biome is None:
        return event
    return {
        **event,
        "description": f"{event['description']} {biome.event_epilogue}",
    }


def _event_description(
        event: dict[str, object], biome: Biome
        ) -> str:
    return f"{event['description']} {biome.event_epilogue}"


def apply_event_effects(
        health: int, max_health: int, credits: int,
        potions: int, bombs: int, reward: EventReward,
        penalty: EventPenalty, capacity: int = 5
        ) -> tuple[int, int, int, int]:
    """Apply event resources while respecting health and inventory bounds."""
    if (type(max_health) is not int or max_health < 1
            or type(health) is not int or not 0 <= health <= max_health
            or type(credits) is not int or credits < 0
            or type(potions) is not int or potions < 0
            or type(bombs) is not int or bombs < 0
            or type(capacity) is not int or capacity < 1
            or potions > capacity or bombs > capacity):
        raise ValueError("Event resources are invalid")
    health = max(0, min(max_health, health + reward.health - penalty.health))
    potion_total = potions + reward.potions - penalty.potions
    bomb_total = bombs + reward.bombs - penalty.bombs
    credits = max(
        0,
        credits + reward.credits - penalty.credits
        + max(0, potion_total - capacity)
        + max(0, bomb_total - capacity),
    )
    potions = max(0, min(capacity, potion_total))
    bombs = max(0, min(capacity, bomb_total))
    return health, credits, potions, bombs


def place_floor_events(
        grid: list[list[int]], entry: Cell, exit_: Cell, root_seed: int,
        floor: int, occupied: set[Cell] | None = None,
        limit: int = 1, guarantee_traveler: bool = False
        ) -> tuple[DungeonEvent, ...]:
    """Place events on open passages using an isolated deterministic stream."""
    if type(limit) is not int or limit < 0:
        raise ValueError("Event limit must be a non-negative integer")
    if type(guarantee_traveler) is not bool:
        raise ValueError("Traveler placement flag must be a boolean")
    blocked = set(occupied or ())
    candidates = []
    for y, row in enumerate(grid):
        for x, walls in enumerate(row):
            position = (x, y)
            if position in (entry, exit_) or position in blocked:
                continue
            if sum(not walls & wall for wall in WALLS) == 2:
                candidates.append(position)
    rng = random.Random(derive_subseed(root_seed, floor, "events"))
    biome = biome_for_floor(root_seed, floor)
    rng.shuffle(candidates)
    result: list[DungeonEvent] = []
    if guarantee_traveler and limit and candidates:
        traveler = next(
            (event for event in EVENTS if event["key"] == "traveler"),
            None
        )
        if traveler is None:
            raise ContentValidationError(
                "A scheduled merchant requires a traveler event definition"
            )
        position = candidates.pop()
        result.append(DungeonEvent(
            str(traveler["key"]),
            str(traveler["title"]),
            _event_description(traveler, biome),
            position,
        ))
        limit -= 1

    selected: list[dict[str, object]] = []
    if limit:
        event_options = [
            event for event in EVENTS
            if event["key"] != "traveler" and "biome" not in event
        ]
        regional_events = [
            event for event in EVENTS
            if event.get("biome") == biome.key
        ]
        if regional_events:
            selected.append(rng.choice(regional_events))
        rng.shuffle(event_options)
        seen_descriptions = {
            str(event["description"]) for event in selected
        }
        for event in event_options:
            if len(selected) >= limit:
                break
            description = str(event["description"])
            if description in seen_descriptions:
                continue
            seen_descriptions.add(description)
            selected.append(event)
            if len(selected) == limit:
                break
    for position, event in zip(candidates, selected):
        result.append(DungeonEvent(
            str(event["key"]),
            str(event["title"]),
            _event_description(event, biome),
            position,
        ))
    return tuple(result)
