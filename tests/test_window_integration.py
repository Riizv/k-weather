import unittest
from unittest.mock import patch

import pandas as pd

from tests.fake_tk import tk

from app.window import WeatherApp


class FakeFetcher:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def fetch_hourly(self, latitude, longitude, past_days):
        self.calls.append((latitude, longitude, past_days))
        if self.error is not None:
            raise self.error
        return self.result


def frame(rows=1):
    return pd.DataFrame(
        {
            "date": [pd.Timestamp("2026-01-01 12:00")] * rows,
            "temperature_2m": [1.25] * rows,
        }
    )


class ImmediateThread:
    def __init__(self, target, args, daemon):
        self.target = target
        self.args = args
        self.daemon = daemon

    def start(self):
        self.target(*self.args)


class WindowIntegrationTests(unittest.TestCase):
    def setUp(self):
        tk.messagebox.showerror.reset_mock()
        self.fetcher = FakeFetcher(result=frame())
        self.app = WeatherApp(lambda: self.fetcher)

    def tearDown(self):
        if not self.app.destroyed:
            self.app._on_close()

    def test_original_ui_and_simulation_panel_are_constructed(self):
        self.assertEqual(self.app.title_text, "Weather - Open-Meteo")
        self.assertEqual(self.app.geometry_text, "980x640")
        self.assertEqual(self.app.lat_entry.get(), "50.0614")
        self.assertEqual(self.app.lon_entry.get(), "19.9366")
        self.assertEqual(self.app.days_entry.get(), "7")
        self.assertEqual(self.app.map_widget.position, (50.0614, 19.9366))
        self.assertIsNotNone(self.app.simulation_panel)
        self.assertEqual(self.app.map_widget.polygon_calls, [])
        self.assertIsNotNone(self.app._poll_id)

    def test_panel_draws_grid_on_the_existing_map(self):
        self.app.simulation_panel.load_demo()
        self.assertEqual(len(self.app.map_widget.polygon_calls), 81)
        self.assertIsNotNone(self.app.map_widget.bounds)
        self.assertIsNotNone(self.app.simulation_panel._demo)

    def test_map_click_clears_stale_overlay(self):
        self.app.simulation_panel.load_demo()
        polygons = list(self.app.map_widget.polygons)
        self.app.on_map_click((51.25, 20.5))
        self.assertIsNone(self.app.simulation_panel._demo)
        self.assertTrue(all(polygon.deleted for polygon in polygons))
        self.assertEqual(self.app.lat_entry.get(), "51.2500")
        self.assertEqual(self.app.lon_entry.get(), "20.5000")
        self.assertEqual(self.app.marker.position, (51.25, 20.5))

    def test_fetch_clears_overlay_and_preserves_coordinate_override(self):
        self.app.simulation_panel.load_demo()
        with patch("app.window.threading.Thread", ImmediateThread):
            self.app.on_fetch()
        self.assertIsNone(self.app.simulation_panel._demo)
        self.assertTrue(self.app._busy)
        self.assertEqual(self.fetcher.calls, [(50.0614, 19.9366, 7)])
        self.app._poll_events()
        self.assertFalse(self.app._busy)
        self.assertEqual(len(self.app.tree.rows), 1)
        self.assertEqual(self.app.status.options["text"], "Fetched 1 rows")

    def test_invalid_fetch_parameters_keep_existing_demo(self):
        self.app.simulation_panel.load_demo()
        self.app.days_entry.value = "not-an-int"
        self.app.on_fetch()
        self.assertIsNotNone(self.app.simulation_panel._demo)
        self.assertFalse(self.app._busy)
        tk.messagebox.showerror.assert_called_once()

    def test_fetch_error_restores_controls(self):
        self.app._busy = True
        self.app._events.put(("error", (50.0, 19.0, RuntimeError("network"))))
        self.app._poll_events()
        self.assertFalse(self.app._busy)
        self.assertEqual(self.app.status.options["text"], "Fetch error")
        tk.messagebox.showerror.assert_called_once()

    def test_close_closes_panel_and_cancels_fetch_poll(self):
        self.app.simulation_panel.load_demo()
        self.app.simulation_panel.play()
        poll_id = self.app._poll_id
        self.app._on_close()
        self.assertTrue(self.app._closing)
        self.assertTrue(self.app.destroyed)
        self.assertTrue(self.app.simulation_panel._closing)
        self.assertIn(poll_id, self.app.cancelled)


if __name__ == "__main__":
    unittest.main()
