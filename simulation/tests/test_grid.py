import math
import unittest

from simulation.engine.grid import Grid, sample_bilinear


def linear_grid() -> Grid:
    return Grid.from_rows(
        [[2 * col + 3 * row + 5 for col in range(3)] for row in range(3)]
    )


class BilinearTests(unittest.TestCase):
    def test_last_corner_is_exact(self) -> None:
        self.assertEqual(sample_bilinear(linear_grid(), 2.0, 2.0), 15.0)

    def test_single_cell_grid_is_supported(self) -> None:
        grid = Grid.from_rows([[7.0]])
        self.assertEqual(sample_bilinear(grid, 0.0, 0.0), 7.0)

    def test_linear_field_is_interpolated_exactly(self) -> None:
        self.assertAlmostEqual(sample_bilinear(linear_grid(), 0.25, 0.5), 7.0)

    def test_outside_point_is_rejected_by_default(self) -> None:
        with self.assertRaises(ValueError):
            sample_bilinear(linear_grid(), -0.01, 0.0)

    def test_clamp_is_explicit(self) -> None:
        grid = linear_grid()
        self.assertEqual(
            sample_bilinear(grid, -10.0, 0.0, outside="clamp"),
            sample_bilinear(grid, 0.0, 0.0),
        )

    def test_missing_cell_with_zero_weight_does_not_poison_sample(self) -> None:
        grid = Grid.from_rows([[1.0, None], [3.0, 4.0]])
        self.assertEqual(sample_bilinear(grid, 0.0, 0.0), 1.0)

    def test_missing_cell_with_nonzero_weight_returns_none(self) -> None:
        grid = Grid.from_rows([[1.0, None], [3.0, 4.0]])
        self.assertIsNone(sample_bilinear(grid, 0.5, 0.0))

    def test_ragged_grid_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Grid.from_rows([[1.0, 2.0], [3.0]])

    def test_invalid_spacing_is_rejected(self) -> None:
        for spacing in (0.0, -1.0, math.nan, math.inf):
            with self.subTest(spacing=spacing), self.assertRaises(ValueError):
                Grid.from_rows([[1.0]], dx_m=spacing)

    def test_non_finite_cell_is_rejected(self) -> None:
        for value in (math.nan, math.inf, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Grid.from_rows([[value]])


if __name__ == "__main__":
    unittest.main()
