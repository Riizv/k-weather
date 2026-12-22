import math
import unittest

from simulation.engine.wind import wind_components


class WindTests(unittest.TestCase):
    def test_cardinal_directions_follow_meteorological_convention(self) -> None:
        cases = (
            (0.0, (0.0, -10.0)),
            (90.0, (-10.0, 0.0)),
            (180.0, (0.0, 10.0)),
            (270.0, (10.0, 0.0)),
        )
        for direction, expected in cases:
            with self.subTest(direction=direction):
                u, v = wind_components(10.0, direction)
                self.assertAlmostEqual(u, expected[0])
                self.assertAlmostEqual(v, expected[1])

    def test_calm_wind_is_zero(self) -> None:
        self.assertEqual(wind_components(0.0, 123.0), (0.0, 0.0))

    def test_invalid_speed_is_rejected(self) -> None:
        for speed in (-1.0, math.nan, math.inf):
            with self.subTest(speed=speed), self.assertRaises(ValueError):
                wind_components(speed, 0.0)

    def test_invalid_direction_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            wind_components(1.0, math.nan)


if __name__ == "__main__":
    unittest.main()
