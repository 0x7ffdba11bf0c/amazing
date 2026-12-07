"""Tests for autonomous dungeon monster movement."""

import unittest

from gameplay.monster_ai import wander_monsters
from maze_generator import Cell, Grid, MazeGenerator
from ui.sprite_assets import map_monster_sprite


class FixedRng:
    def __init__(self, value: float) -> None:
        self.value = value

    def random(self) -> float:
        return self.value

    @staticmethod
    def choice(options: list[Cell]) -> Cell:
        return options[0]


class MonsterAiTests(unittest.TestCase):
    def test_revealed_monster_can_wander_to_an_open_cell(self) -> None:
        grid: Grid = [[0] * 3 for _ in range(3)]
        monsters = {(1, 1)}
        discovered = {(x, y) for y in range(3) for x in range(3)}

        wander_monsters(
            grid, monsters, (2, 2), discovered,
            {(0, 0), (2, 2)}, FixedRng(0.0)  # type: ignore[arg-type]
        )

        self.assertEqual(monsters, {(1, 0)})

    def test_monster_moves_even_when_far_from_player(self) -> None:
        grid: Grid = [[0] * 8 for _ in range(8)]
        monsters = {(0, 0)}
        discovered = {(x, y) for y in range(8) for x in range(8)}

        wander_monsters(
            grid, monsters, (7, 7), discovered, set(),
            FixedRng(1.0)  # type: ignore[arg-type]
        )

        self.assertNotEqual(monsters, {(0, 0)})

    def test_monster_keeps_its_sprite_origin_when_it_moves(self) -> None:
        grid: Grid = [[0] * 3 for _ in range(3)]
        monsters = {(1, 1)}
        origin = (1, 1)
        sprite_origins = {(1, 1): origin}
        original_sprite = map_monster_sprite("catacombs", *origin)

        wander_monsters(
            grid, monsters, (2, 2),
            {(x, y) for y in range(3) for x in range(3)},
            {(2, 2)}, FixedRng(0.0), sprite_origins  # type: ignore[arg-type]
        )

        self.assertEqual(len(monsters), 1)
        destination = next(iter(monsters))
        self.assertEqual(sprite_origins, {destination: origin})
        self.assertEqual(
            map_monster_sprite("catacombs", *sprite_origins[destination]),
            original_sprite,
        )

    def test_monster_cannot_cross_a_wall(self) -> None:
        grid: Grid = [[15] * 3 for _ in range(3)]
        grid[1][1] &= ~MazeGenerator.E
        grid[1][2] &= ~MazeGenerator.W
        monsters = {(1, 1)}
        discovered = {(x, y) for y in range(3) for x in range(3)}

        wander_monsters(
            grid, monsters, (0, 0), discovered,
            {(0, 0)}, FixedRng(0.0)  # type: ignore[arg-type]
        )

        self.assertEqual(monsters, {(2, 1)})

    def test_monster_stays_when_all_adjacent_cells_are_blocked(self) -> None:
        grid: Grid = [[0, 0], [0, 0]]
        monsters = {(0, 0)}

        wander_monsters(
            grid, monsters, (1, 0), {(0, 0), (0, 1), (1, 0)},
            {(0, 1)}, FixedRng(0.0)  # type: ignore[arg-type]
        )

        self.assertEqual(monsters, {(0, 0)})

    def test_monster_moves_on_each_update_when_possible(self) -> None:
        grid: Grid = [[0] * 3 for _ in range(3)]
        monsters = {(1, 1)}
        discovered = {(x, y) for y in range(3) for x in range(3)}

        wander_monsters(
            grid, monsters, (2, 2), discovered,
            {(2, 2)}, FixedRng(1.0)  # type: ignore[arg-type]
        )

        self.assertNotEqual(monsters, {(1, 1)})


if __name__ == "__main__":
    unittest.main()
