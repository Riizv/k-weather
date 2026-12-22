import math
import unittest

from simulation.engine.advection import (
    cfl_time_step,
    grid_velocity,
    rk2_step,
    semi_lagrangian,
)
from simulation.engine.grid import Grid


def constant_grid(nrows: int, ncols: int, value: float | None) -> Grid:
    return Grid.from_rows([[value] * ncols for _ in range(nrows)])


class GridVelocityTests(unittest.TestCase):
    def test_default_axis_directions_preserve_east_and_north_signs(self) -> None:
        u, v = grid_velocity(10.0, 5.0, 1000.0, 2000.0)
        self.assertAlmostEqual(u, 0.01)
        self.assertAlmostEqual(v, 0.0025)

    def test_axis_direction_changes_component_sign(self) -> None:
        u, v = grid_velocity(
            10.0,
            5.0,
            1000.0,
            2000.0,
            latitude_direction="north_to_south",
            longitude_direction="east_to_west",
        )
        self.assertAlmostEqual(u, -0.01)
        self.assertAlmostEqual(v, -0.0025)

    def test_invalid_velocity_spacing_and_direction_are_rejected(self) -> None:
        cases = (
            {"u_ms": math.nan, "v_ms": 1.0, "dx_m": 1.0, "dy_m": 1.0},
            {"u_ms": 1.0, "v_ms": 1.0, "dx_m": 0.0, "dy_m": 1.0},
            {
                "u_ms": 1.0,
                "v_ms": 1.0,
                "dx_m": 1.0,
                "dy_m": 1.0,
                "latitude_direction": "unknown",
            },
        )
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                grid_velocity(**kwargs)


class CflTests(unittest.TestCase):
    def test_axis_aligned_wind(self) -> None:
        self.assertEqual(cfl_time_step(20.0, 0.0, 10_000.0, 10_000.0), 250.0)

    def test_diagonal_wind_uses_both_components(self) -> None:
        component = 20.0 / math.sqrt(2.0)
        self.assertAlmostEqual(
            cfl_time_step(component, component, 10_000.0, 10_000.0),
            176.7766952966369,
        )

    def test_zero_wind_has_no_cfl_limit(self) -> None:
        self.assertTrue(math.isinf(cfl_time_step(0.0, 0.0, 1.0, 1.0)))

    def test_invalid_safety_is_rejected(self) -> None:
        for safety in (0.0, -0.1, 1.1, math.nan):
            with self.subTest(safety=safety), self.assertRaises(ValueError):
                cfl_time_step(1.0, 1.0, 1.0, 1.0, safety=safety)


class IntegratorTests(unittest.TestCase):
    def test_rk2_is_exact_for_constant_wind(self) -> None:
        x, y = rk2_step(1.0, 1.0, 0.0, 0.5, lambda x, y, t: (2.0, -1.0))
        self.assertAlmostEqual(x, 2.0)
        self.assertAlmostEqual(y, 0.5)

    def test_rk2_rotation_converges_at_second_order(self) -> None:
        def error(steps: int) -> float:
            dt = 2.0 * math.pi / steps
            x, y, t = 1.0, 0.0, 0.0
            for _ in range(steps):
                x, y = rk2_step(x, y, t, dt, lambda x, y, t: (-y, x))
                t += dt
            return math.hypot(x - 1.0, y)

        coarse = error(200)
        fine = error(400)
        self.assertLess(coarse, 0.0011)
        self.assertGreater(coarse / fine, 3.5)


class AdvectionTests(unittest.TestCase):
    def test_constant_field_remains_constant(self) -> None:
        field = constant_grid(4, 4, 3.0)
        u = constant_grid(4, 4, 0.25)
        v = constant_grid(4, 4, -0.1)
        result = semi_lagrangian(field, u, v, 0.5, outside="clamp")
        for row in result.values:
            for value in row:
                self.assertAlmostEqual(value, 3.0)

    def test_linear_field_has_exact_interior_source_value(self) -> None:
        field = Grid.from_rows(
            [[2 * col + 3 * row + 5 for col in range(5)] for row in range(5)]
        )
        u = constant_grid(5, 5, 0.25)
        v = constant_grid(5, 5, 0.0)
        result = semi_lagrangian(field, u, v, 1.0, outside="clamp")
        self.assertAlmostEqual(result.values[2][2], 14.5)

    def test_missing_wind_produces_missing_output(self) -> None:
        field = constant_grid(2, 2, 1.0)
        u = Grid.from_rows([[None, 0.0], [0.0, 0.0]])
        v = constant_grid(2, 2, 0.0)
        result = semi_lagrangian(field, u, v, 1.0)
        self.assertIsNone(result.values[0][0])

    def test_leaving_trajectory_is_rejected_by_default(self) -> None:
        field = constant_grid(3, 3, 1.0)
        u = constant_grid(3, 3, 1.0)
        v = constant_grid(3, 3, 0.0)
        with self.assertRaises(ValueError):
            semi_lagrangian(field, u, v, 1.0)

    def test_negative_dt_is_rejected(self) -> None:
        field = constant_grid(2, 2, 1.0)
        with self.assertRaises(ValueError):
            semi_lagrangian(field, field, field, -1.0)


if __name__ == "__main__":
    unittest.main()
