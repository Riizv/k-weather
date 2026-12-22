import unittest
from dataclasses import replace

from app.map_overlay import PrecipitationMapRenderer, precipitation_colors
from simulation.engine.frame import Frame
from simulation.engine.grid import Grid
from simulation.georeferencing import MapGeoreferencing


class FakePolygon:
    def __init__(self) -> None:
        self.deleted = False

    def delete(self) -> None:
        self.deleted = True


class FakeMap:
    def __init__(self) -> None:
        self.calls = []
        self.polygons = []
        self.bounds = None

    def set_polygon(self, position_list, **kwargs):
        polygon = FakePolygon()
        self.calls.append((position_list, kwargs))
        self.polygons.append(polygon)
        return polygon

    def fit_bounding_box(self, top_left, bottom_right):
        self.bounds = (top_left, bottom_right)


def make_frame(directions: bool = True) -> Frame:
    return Frame(
        values=Grid.from_rows([[None, 0.0], [1.0, 5.0]], dx_m=1_000.0, dy_m=1_000.0),
        timestamp=0,
        interval_seconds=60,
        variable="precipitation",
        unit="mm",
        latitude_direction="north_to_south" if directions else "south_to_north",
        longitude_direction="west_to_east",
    )


class PrecipitationColorTests(unittest.TestCase):
    def test_missing_zero_and_positive_values_are_distinct(self) -> None:
        missing_fill, missing_outline = precipitation_colors(None, 10.0)
        zero_fill, zero_outline = precipitation_colors(0.0, 10.0)
        positive_fill, _ = precipitation_colors(5.0, 10.0)
        self.assertIsNone(missing_fill)
        self.assertIsNone(zero_fill)
        self.assertIsNotNone(positive_fill)
        self.assertNotEqual(missing_outline, zero_outline)

    def test_invalid_values_are_rejected(self) -> None:
        for value in (-1.0, float("nan"), float("inf"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                precipitation_colors(value, 10.0)
        with self.assertRaises(ValueError):
            precipitation_colors(1.0, 0.0)


class PrecipitationMapRendererTests(unittest.TestCase):
    def setUp(self) -> None:
        self.map = FakeMap()
        self.renderer = PrecipitationMapRenderer(
            self.map,
            MapGeoreferencing(50.0, 20.0),
            maximum_value=10.0,
        )

    def test_render_draws_every_cell_and_fit_uses_grid_bounds(self) -> None:
        frame = make_frame()
        self.assertEqual(self.renderer.render(frame), 4)
        self.assertEqual(len(self.map.calls), 4)
        self.assertTrue(all(len(call[0]) == 4 for call in self.map.calls))
        self.renderer.fit_to_grid(frame)
        self.assertIsNotNone(self.map.bounds)

    def test_rerender_deletes_only_previous_renderer_polygons(self) -> None:
        external = FakePolygon()
        self.map.polygons.append(external)
        self.renderer.render(make_frame())
        previous = list(self.map.polygons[1:])
        self.renderer.render(make_frame())
        current = list(self.map.polygons[5:])
        self.assertTrue(all(polygon.deleted for polygon in previous))
        self.assertFalse(external.deleted)
        self.renderer.clear()
        self.assertTrue(all(polygon.deleted for polygon in current))
        self.assertFalse(external.deleted)

    def test_missing_and_zero_cells_are_not_filled(self) -> None:
        self.renderer.render(make_frame())
        self.assertIsNone(self.map.calls[0][1]["fill_color"])
        self.assertIsNone(self.map.calls[1][1]["fill_color"])
        self.assertIsNotNone(self.map.calls[2][1]["fill_color"])

    def test_wrong_frame_contract_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.renderer.render(make_frame(directions=False))
        frame = replace(make_frame(), variable="temperature_2m")
        with self.assertRaises(ValueError):
            self.renderer.render(frame)

    def test_invalid_cell_does_not_clear_the_previous_overlay(self) -> None:
        self.renderer.render(make_frame())
        previous = list(self.map.polygons)
        invalid_grid = Grid.from_rows([[1.0, -1.0], [2.0, 3.0]])
        invalid_frame = replace(make_frame(), values=invalid_grid)
        with self.assertRaises(ValueError):
            self.renderer.render(invalid_frame)
        self.assertTrue(all(not polygon.deleted for polygon in previous))


if __name__ == "__main__":
    unittest.main()
