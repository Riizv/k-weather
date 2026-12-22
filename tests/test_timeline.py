import math
import unittest

from app.timeline import AnimationClock


class AnimationClockTests(unittest.TestCase):
    def test_first_call_has_zero_delta(self) -> None:
        clock = AnimationClock()
        self.assertEqual(clock.delta(10.0), 0.0)

    def test_normal_delta_is_measured(self) -> None:
        clock = AnimationClock()
        clock.delta(10.0)
        self.assertAlmostEqual(clock.delta(10.05), 0.05)

    def test_long_pause_is_capped(self) -> None:
        clock = AnimationClock(max_delta=0.25)
        clock.delta(10.0)
        self.assertEqual(clock.delta(100.0), 0.25)

    def test_backwards_or_non_finite_time_is_rejected(self) -> None:
        clock = AnimationClock()
        clock.delta(10.0)
        for now in (9.0, math.nan, math.inf):
            with self.subTest(now=now), self.assertRaises(ValueError):
                clock.delta(now)

    def test_invalid_cap_is_rejected(self) -> None:
        for cap in (0.0, -1.0, math.nan):
            with self.subTest(cap=cap), self.assertRaises(ValueError):
                AnimationClock(max_delta=cap)


if __name__ == "__main__":
    unittest.main()
