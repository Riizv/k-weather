import random
import unittest

from simulation.engine.grid import Grid
from simulation.engine.motion import match_block


def constant_grid(nrows: int, ncols: int, value: float | None) -> Grid:
    return Grid.from_rows([[value] * ncols for _ in range(nrows)])


class BlockMatchingTests(unittest.TestCase):
    def setUp(self) -> None:
        rng = random.Random(11)
        self.previous = Grid.from_rows(
            [[rng.random() for _ in range(9)] for _ in range(9)]
        )

    def shifted_grid(self, dx: int, dy: int) -> Grid:
        rows: list[list[float | None]] = [
            [None] * self.previous.ncols for _ in range(self.previous.nrows)
        ]
        for row in range(self.previous.nrows):
            for col in range(self.previous.ncols):
                target_row = row + dy
                target_col = col + dx
                if (
                    0 <= target_row < self.previous.nrows
                    and 0 <= target_col < self.previous.ncols
                ):
                    rows[target_row][target_col] = self.previous.values[row][col]
        return Grid.from_rows(rows)

    def test_known_shift_is_recovered(self) -> None:
        current = self.shifted_grid(dx=1, dy=-1)
        match = match_block(
            self.previous,
            current,
            4,
            4,
            block_radius=1,
            search_radius=2,
        )
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual((match.dx, match.dy), (1, -1))
        self.assertEqual(match.sad, 0.0)
        self.assertGreater(match.confidence, 0.9)

    def test_flat_field_has_zero_confidence(self) -> None:
        previous = constant_grid(5, 5, 1.0)
        current = constant_grid(5, 5, 1.0)
        match = match_block(previous, current, 2, 2, block_radius=1, search_radius=1)
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.confidence, 0.0)

    def test_missing_blocks_produce_no_match(self) -> None:
        current = constant_grid(9, 9, None)
        self.assertIsNone(match_block(self.previous, current, 4, 4))

    def test_border_block_is_not_matched(self) -> None:
        self.assertIsNone(match_block(self.previous, self.previous, 0, 4))

    def test_shape_mismatch_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            match_block(self.previous, constant_grid(2, 2, 1.0), 1, 1)

    def test_negative_radius_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            match_block(self.previous, self.previous, 4, 4, block_radius=-1)


if __name__ == "__main__":
    unittest.main()
