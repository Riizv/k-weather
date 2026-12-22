import io
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone

from app.map_overlay import PrecipitationMapRenderer
from simulation.demo import build_synthetic_demo, main
from simulation.georeferencing import MapGeoreferencing


FIXED_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


class FakePolygon:
    def __init__(self) -> None:
        self.deleted = False

    def delete(self) -> None:
        self.deleted = True


class FakeMap:
    def __init__(self) -> None:
        self.polygons = []
        self.bounds = None

    def set_polygon(self, position_list, **kwargs):
        polygon = FakePolygon()
        self.polygons.append(polygon)
        return polygon

    def fit_bounding_box(self, top_left, bottom_right):
        self.bounds = (top_left, bottom_right)


def small_demo():
    return build_synthetic_demo(
        nrows=5,
        ncols=5,
        dx_m=2_000.0,
        dy_m=2_000.0,
        step_seconds=60,
        time_scale=60.0,
        fetched_at=FIXED_TIME,
    )


class SyntheticDemoTests(unittest.TestCase):
    def test_demo_is_deterministic_and_preserves_engine_contract(self) -> None:
        first = small_demo()
        second = small_demo()
        self.assertEqual(
            first.controller.current_frame.values.values,
            second.controller.current_frame.values.values,
        )
        first.controller.step_once()
        second.controller.step_once()
        current = first.controller.current_frame
        self.assertEqual(
            current.values.values,
            second.controller.current_frame.values.values,
        )
        self.assertEqual(current.timestamp, 60)
        self.assertEqual(current.values.shape, (5, 5))
        self.assertEqual(current.values.dx_m, 2_000.0)
        self.assertEqual(current.latitude_direction, "north_to_south")
        self.assertEqual(first.provenance.fetched_at, FIXED_TIME)
        self.assertEqual(first.provenance.endpoint, "synthetic://demo")

    def test_multiple_steps_keep_values_valid_without_missing_cells(self) -> None:
        demo = small_demo()
        for _ in range(5):
            frame = demo.controller.step_once()
            values = [value for row in frame.values.values for value in row]
            self.assertTrue(all(value is not None for value in values))
            self.assertTrue(all(value >= 0.0 for value in values))

    def test_controller_engine_and_map_renderer_work_together(self) -> None:
        demo = small_demo()
        map_widget = FakeMap()
        renderer = PrecipitationMapRenderer(
            map_widget,
            demo.georeferencing,
            maximum_value=demo.color_maximum,
        )
        renderer.fit_to_grid(demo.controller.current_frame)
        self.assertEqual(renderer.render(demo.controller.current_frame), 25)
        previous = list(map_widget.polygons)
        demo.controller.play()
        self.assertEqual(demo.controller.advance(1.0), 1)
        self.assertEqual(renderer.render(demo.controller.current_frame), 25)
        self.assertTrue(all(polygon.deleted for polygon in previous))
        self.assertIsNotNone(map_widget.bounds)
        self.assertEqual(demo.controller.elapsed_seconds, 60)

    def test_console_demo_runs_three_real_engine_steps(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            main()
        lines = output.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertIn("t=   0s", lines[0])
        self.assertIn("t= 180s", lines[-1])
        self.assertIn("missing=0", lines[-1])

    def test_invalid_cfl_step_and_naive_provenance_time_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "CFL"):
            build_synthetic_demo(step_seconds=1_000)
        with self.assertRaises(ValueError):
            build_synthetic_demo(fetched_at=datetime(2026, 1, 1))

    def test_georeferencing_is_centered_on_requested_point(self) -> None:
        demo = build_synthetic_demo(51.25, 20.5, fetched_at=FIXED_TIME)
        self.assertEqual(demo.georeferencing, MapGeoreferencing(51.25, 20.5))
        center = demo.georeferencing.cell_center(
            demo.controller.current_frame.values,
            4,
            4,
        )
        self.assertEqual(center, (51.25, 20.5))


if __name__ == "__main__":
    unittest.main()
