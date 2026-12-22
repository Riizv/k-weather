import math
import unittest

from simulation.controller import SimulationController
from simulation.engine.frame import Frame
from simulation.engine.grid import Grid


def make_frame() -> Frame:
    return Frame(
        values=Grid.from_rows([[1.0, 2.0], [3.0, 4.0]], dx_m=10.0, dy_m=20.0),
        timestamp=100,
        interval_seconds=10,
        variable="precipitation",
        unit="mm",
    )


def add_one(grid: Grid, dt: float) -> Grid:
    return Grid.from_rows(
        [[value + 1.0 for value in row] for row in grid.values],
        dx_m=grid.dx_m,
        dy_m=grid.dy_m,
    )


class SimulationControllerTests(unittest.TestCase):
    def test_paused_controller_does_not_advance(self) -> None:
        controller = SimulationController(make_frame(), add_one)
        self.assertEqual(controller.advance(100.0), 0)
        self.assertEqual(controller.steps_taken, 0)
        self.assertEqual(controller.current_frame.timestamp, 100)

    def test_play_accumulates_fractional_time(self) -> None:
        controller = SimulationController(make_frame(), add_one, time_scale=2.0)
        controller.play()
        self.assertEqual(controller.advance(2.0), 0)
        self.assertEqual(controller.advance(3.0), 1)
        self.assertEqual(controller.elapsed_seconds, 10)
        self.assertEqual(controller.current_frame.values.values[0][0], 2.0)
        self.assertEqual(controller.revision, 1)

    def test_advance_can_take_multiple_steps_and_keep_remainder(self) -> None:
        controller = SimulationController(make_frame(), add_one)
        controller.play()
        self.assertEqual(controller.advance(25.0), 2)
        self.assertEqual(controller.steps_taken, 2)
        self.assertEqual(controller.accumulated_seconds, 5.0)

    def test_pause_preserves_partial_progress(self) -> None:
        controller = SimulationController(make_frame(), add_one)
        controller.play()
        controller.advance(4.0)
        controller.pause()
        self.assertEqual(controller.advance(100.0), 0)
        controller.play()
        self.assertEqual(controller.advance(6.0), 1)

    def test_manual_step_and_reset_are_deterministic(self) -> None:
        initial = make_frame()
        controller = SimulationController(initial, add_one)
        stepped = controller.step_once()
        self.assertEqual(stepped.timestamp, 110)
        self.assertEqual(stepped.values.values[0][0], 2.0)
        controller.reset()
        self.assertIs(controller.current_frame, initial)
        self.assertEqual(controller.steps_taken, 0)
        self.assertEqual(controller.accumulated_seconds, 0.0)
        self.assertFalse(controller.playing)
        self.assertEqual(controller.revision, 2)

    def test_max_steps_stops_playback(self) -> None:
        controller = SimulationController(make_frame(), add_one, max_steps=1)
        controller.play()
        self.assertEqual(controller.advance(100.0), 1)
        self.assertFalse(controller.playing)
        controller.step_once()
        self.assertEqual(controller.steps_taken, 1)

    def test_stepper_error_pauses_and_propagates(self) -> None:
        def fail(grid: Grid, dt: float) -> Grid:
            raise RuntimeError("engine failed")

        controller = SimulationController(make_frame(), fail)
        controller.play()
        with self.assertRaisesRegex(RuntimeError, "engine failed"):
            controller.advance(10.0)
        self.assertFalse(controller.playing)
        self.assertEqual(controller.accumulated_seconds, 0.0)

    def test_invalid_step_result_pauses(self) -> None:
        controller = SimulationController(
            make_frame(),
            lambda grid, dt: Grid.from_rows([[1.0]]),
        )
        controller.play()
        with self.assertRaisesRegex(ValueError, "preserve the grid shape"):
            controller.advance(10.0)
        self.assertFalse(controller.playing)

    def test_stepper_receives_the_frame_interval(self) -> None:
        calls = []

        def record(grid: Grid, dt: float) -> Grid:
            calls.append((grid, dt))
            return grid

        controller = SimulationController(make_frame(), record)
        controller.step_once()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], 10.0)

    def test_invalid_time_and_configuration_are_rejected(self) -> None:
        controller = SimulationController(make_frame(), add_one)
        for dt in (-1.0, math.nan, math.inf, True):
            with self.subTest(dt=dt), self.assertRaises(ValueError):
                controller.advance(dt)
        for time_scale in (0.0, -1.0, math.nan, True):
            with self.subTest(time_scale=time_scale), self.assertRaises(ValueError):
                SimulationController(make_frame(), add_one, time_scale=time_scale)
        for max_steps in (-1, True):
            with self.subTest(max_steps=max_steps), self.assertRaises(ValueError):
                SimulationController(make_frame(), add_one, max_steps=max_steps)


if __name__ == "__main__":
    unittest.main()
