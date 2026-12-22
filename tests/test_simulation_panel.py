import unittest
from datetime import datetime, timezone

from tests.fake_tk import FakeMap, FakeWidget, tk

from app.simulation_panel import SimulationPanel
from simulation.demo import build_synthetic_demo


FIXED_TIME = datetime(2026, 1, 1, tzinfo=timezone.utc)


class SimulationPanelTests(unittest.TestCase):
    def setUp(self):
        self.map = FakeMap()
        self.errors = []
        self.panel = SimulationPanel(
            FakeWidget(),
            map_widget=self.map,
            coordinate_provider=lambda: (50.0614, 19.9366),
            error_handler=lambda message, error: self.errors.append((message, error)),
            demo_factory=lambda latitude, longitude: build_synthetic_demo(
                latitude,
                longitude,
                nrows=5,
                ncols=5,
                dx_m=2_000.0,
                dy_m=2_000.0,
                fetched_at=FIXED_TIME,
            ),
        )

    def test_load_demo_draws_grid_and_fits_map(self):
        self.panel.load_demo()
        self.assertIsNotNone(self.panel._demo)
        self.assertEqual(len(self.map.polygon_calls), 25)
        self.assertIsNotNone(self.map.bounds)
        self.assertIn("Synthetic data only", self.panel._status.options["text"])
        self.assertEqual(self.errors, [])

    def test_step_advances_engine_and_redraws(self):
        self.panel.load_demo()
        previous = list(self.map.polygons)
        self.panel.step_once()
        controller = self.panel._demo.controller
        self.assertEqual(controller.elapsed_seconds, 60)
        self.assertFalse(controller.playing)
        self.assertTrue(all(polygon.deleted for polygon in previous))
        self.assertEqual(len(self.map.polygon_calls), 50)
        self.assertIn("step 1", self.panel._status.options["text"])

    def test_play_pause_and_explicit_advance(self):
        self.panel.load_demo()
        self.panel.play()
        controller = self.panel._demo.controller
        self.assertTrue(controller.playing)
        scheduled_id = self.panel._animation_after_id
        self.assertIsNotNone(scheduled_id)
        self.assertEqual(self.panel.advance(1.0), 1)
        self.panel.pause()
        self.assertFalse(controller.playing)
        self.assertIsNone(self.panel._animation_after_id)
        self.assertIn(scheduled_id, self.panel.cancelled)
        self.assertEqual(self.panel.advance(1.0), 0)
        self.assertEqual(controller.steps_taken, 1)

    def test_reset_restores_initial_frame(self):
        self.panel.load_demo()
        controller = self.panel._demo.controller
        initial_values = controller.current_frame.values.values
        self.panel.step_once()
        self.panel.reset()
        self.assertEqual(controller.elapsed_seconds, 0)
        self.assertEqual(controller.current_frame.values.values, initial_values)
        self.assertEqual(controller.steps_taken, 0)

    def test_play_without_explicit_load_builds_demo(self):
        self.panel.play()
        self.assertIsNotNone(self.panel._demo)
        self.assertTrue(self.panel._demo.controller.playing)
        self.assertEqual(len(self.map.polygon_calls), 25)

    def test_clear_removes_overlay_and_stops_animation(self):
        self.panel.load_demo()
        self.panel.play()
        polygons = list(self.map.polygons)
        self.panel.clear()
        self.assertIsNone(self.panel._demo)
        self.assertIsNone(self.panel._animation_after_id)
        self.assertTrue(all(polygon.deleted for polygon in polygons))
        self.assertIn("No demo loaded", self.panel._status.options["text"])

    def test_paused_advance_does_not_redraw(self):
        self.panel.load_demo()
        self.assertEqual(self.panel.advance(0.1), 0)
        self.assertEqual(len(self.map.polygon_calls), 25)

    def test_invalid_coordinates_are_reported(self):
        def invalid_coordinates():
            raise ValueError("bad coordinates")

        self.panel._coordinate_provider = invalid_coordinates
        self.panel.load_demo()
        self.assertIsNone(self.panel._demo)
        self.assertEqual(len(self.errors), 1)
        self.assertIsInstance(self.errors[0][1], ValueError)

    def test_close_pauses_and_cancels_animation(self):
        self.panel.load_demo()
        self.panel.play()
        controller = self.panel._demo.controller
        scheduled_id = self.panel._animation_after_id
        self.panel.close()
        self.assertTrue(self.panel._closing)
        self.assertFalse(controller.playing)
        self.assertIn(scheduled_id, self.panel.cancelled)

    def test_failed_initial_render_does_not_leave_loaded_demo(self):
        def fail_polygon(position_list, **kwargs):
            raise RuntimeError("map failed")

        self.map.set_polygon = fail_polygon
        self.panel.load_demo()
        self.assertIsNone(self.panel._demo)
        self.assertIsNone(self.panel._renderer)
        self.assertEqual(len(self.errors), 1)
        self.assertIn("No demo loaded", self.panel._status.options["text"])


if __name__ == "__main__":
    unittest.main()
