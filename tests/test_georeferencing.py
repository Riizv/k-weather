import math
import unittest

from simulation.engine.grid import Grid
from simulation.georeferencing import METERS_PER_DEGREE_LATITUDE, MapGeoreferencing


class MapGeoreferencingTests(unittest.TestCase):
    def test_single_cell_is_centered_and_polygon_has_expected_order(self) -> None:
        grid = Grid.from_rows([[1.0]], dx_m=1_000.0, dy_m=2_000.0)
        geo = MapGeoreferencing(50.0, 20.0)
        self.assertEqual(geo.cell_center(grid, 0, 0), (50.0, 20.0))
        northwest, northeast, southeast, southwest = geo.cell_polygon(grid, 0, 0)
        expected_lat = 1_000.0 / METERS_PER_DEGREE_LATITUDE
        expected_lon = 500.0 / (
            METERS_PER_DEGREE_LATITUDE * math.cos(math.radians(50.0))
        )
        self.assertAlmostEqual(northwest[0], 50.0 + expected_lat)
        self.assertAlmostEqual(northwest[1], 20.0 - expected_lon)
        self.assertAlmostEqual(northeast[1], 20.0 + expected_lon)
        self.assertAlmostEqual(southeast[0], 50.0 - expected_lat)
        self.assertEqual(southwest[1], northwest[1])

    def test_row_zero_is_north_and_column_zero_is_west(self) -> None:
        grid = Grid.from_rows([[1.0, 2.0], [3.0, 4.0]], dx_m=1_000.0, dy_m=1_000.0)
        geo = MapGeoreferencing(50.0, 20.0)
        northwest = geo.cell_center(grid, 0, 0)
        southeast = geo.cell_center(grid, 1, 1)
        self.assertGreater(northwest[0], 50.0)
        self.assertLess(northwest[1], 20.0)
        self.assertLess(southeast[0], 50.0)
        self.assertGreater(southeast[1], 20.0)

    def test_bounds_contain_every_cell_polygon(self) -> None:
        grid = Grid.from_rows([[1.0, 2.0], [3.0, 4.0]], dx_m=1_000.0, dy_m=1_000.0)
        geo = MapGeoreferencing(50.0, 20.0)
        top_left, bottom_right = geo.bounds(grid)
        for row in range(grid.nrows):
            for col in range(grid.ncols):
                for latitude, longitude in geo.cell_polygon(grid, row, col):
                    self.assertLessEqual(latitude, top_left[0])
                    self.assertGreaterEqual(latitude, bottom_right[0])
                    self.assertGreaterEqual(longitude, top_left[1])
                    self.assertLessEqual(longitude, bottom_right[1])

    def test_invalid_centers_cells_and_large_offsets_are_rejected(self) -> None:
        for coordinates in ((91.0, 20.0), (50.0, 181.0), (90.0, 20.0)):
            with self.subTest(coordinates=coordinates), self.assertRaises(ValueError):
                MapGeoreferencing(*coordinates)
        geo = MapGeoreferencing(50.0, 20.0)
        grid = Grid.from_rows([[1.0]])
        with self.assertRaises(IndexError):
            geo.cell_center(grid, 1, 0)
        with self.assertRaises(TypeError):
            geo.cell_polygon(grid, 0.0, 0)
        dateline_grid = Grid.from_rows([[1.0] * 10 for _ in range(10)], dx_m=100_000.0)
        with self.assertRaises(ValueError):
            MapGeoreferencing(50.0, 179.999).bounds(dateline_grid)


if __name__ == "__main__":
    unittest.main()
