"""Reusable UI component primitives."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ActionChoice:
    key: str
    label: str
    enabled: bool = True


def next_focused_index(
        choices: tuple[ActionChoice, ...],
        current: int,
        direction: int) -> int:
    """Move keyboard focus, skipping disabled choices."""
    if not choices:
        return -1
    if direction not in (-1, 1):
        raise ValueError("Menu direction must be -1 or 1")
    for step in range(1, len(choices) + 1):
        candidate = (
            current + direction * step
        ) % len(choices)
        if choices[candidate].enabled:
            return candidate
    return -1
