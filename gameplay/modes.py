"""Shared mode definitions and deterministic run-rule helpers."""

from dataclasses import dataclass
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class ModeDefinition:
    key: str
    name: str
    description: str
    floor_limit: Optional[int] = None
    difficulty_offset: int = 0


MODES = {
    "endless": ModeDefinition(
        "endless", "RUN INFINI", "Une expedition sans fin."
    ),
    "daily": ModeDefinition(
        "daily", "DEFI QUOTIDIEN",
        "Une seed commune a tous, renouvelee en UTC."
    ),
    "story": ModeDefinition(
        "story", "MODE HISTOIRE",
        "Une campagne en cinq etages.", floor_limit=5
    ),
    "nightmare": ModeDefinition(
        "nightmare", "MODE CAUCHEMAR",
        "Donjon plus dense, ennemis plus puissants.",
        difficulty_offset=2
    ),
    "exploration": ModeDefinition(
        "exploration", "MODE EXPLORATION",
        "Trois etages, davantage de coffres et moins d'ennemis.",
        floor_limit=3
    ),
}

STORY_CHAPTERS = (
    "CHAPITRE I - LA PORTE DES OUBLIES",
    "CHAPITRE II - LES VEILLEURS DE CENDRE",
    "CHAPITRE III - LE PACTE FENDU",
    "CHAPITRE IV - LA COURONNE DES OMBRES",
    "CHAPITRE V - LE COEUR DU LABYRINTHE",
)


def daily_seed(utc_day: date) -> int:
    """Return the shared daily seed for a UTC calendar date."""
    return int(utc_day.strftime("%Y%m%d"))


def difficulty_level(mode: str, floor: int) -> int:
    """Resolve the effective encounter floor for a supported mode."""
    definition = MODES.get(mode)
    if definition is None:
        raise ValueError(f"Unknown game mode: {mode}")
    if type(floor) is not int or floor < 1:
        raise ValueError("Floor must be a positive integer")
    return floor + definition.difficulty_offset


def floor_population(
        mode: str, floor: int, available_cells: int) -> tuple[int, int]:
    """Return bounded monster and treasure counts for a generated floor."""
    definition = MODES.get(mode)
    if definition is None:
        raise ValueError(f"Unknown game mode: {mode}")
    if (type(floor) is not int or floor < 1
            or type(available_cells) is not int or available_cells < 0):
        raise ValueError("Floor population inputs are invalid")

    monsters = 10 + min(floor * 2, 28)
    treasures = 4 + min(floor // 2, 8)
    if mode == "nightmare":
        monsters += 5
    elif mode == "exploration":
        monsters = max(3, monsters // 2)
        treasures += 3
    monsters = min(available_cells, monsters)
    treasures = min(available_cells - monsters, treasures)
    return monsters, treasures
