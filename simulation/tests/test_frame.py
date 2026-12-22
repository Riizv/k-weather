import unittest

from simulation.engine.frame import Frame
from simulation.engine.grid import Grid


def valid_frame() -> Frame:
    return Frame(
        values=Grid.from_rows([[1.0]]),
        timestamp=1_700_000_000,
        interval_seconds=3600,
        variable="precipitation",
        unit="mm",
    )


class FrameTests(unittest.TestCase):
    def test_valid_frame_preserves_metadata(self) -> None:
        frame = valid_frame()
        self.assertEqual(frame.interval_seconds, 3600)
        self.assertEqual(frame.missing_policy, "mask_not_zero")

    def test_missing_values_cannot_be_relabelled_as_zero(self) -> None:
        with self.assertRaises(ValueError):
            Frame(
                values=Grid.from_rows([[1.0]]),
                timestamp=1,
                interval_seconds=3600,
                variable="precipitation",
                unit="mm",
                missing_policy="zero",
            )

    def test_invalid_time_metadata_is_rejected(self) -> None:
        cases = ((-1, 3600), (1, 0), (True, 3600), (1, 3600.0), (1, True))
        for timestamp, interval in cases:
            with self.subTest(timestamp=timestamp, interval=interval), self.assertRaises(ValueError):
                Frame(
                    values=Grid.from_rows([[1.0]]),
                    timestamp=timestamp,
                    interval_seconds=interval,
                    variable="precipitation",
                    unit="mm",
                )

    def test_blank_variable_or_unit_is_rejected(self) -> None:
        for variable, unit in ((" ", "mm"), ("precipitation", "")):
            with self.subTest(variable=variable, unit=unit), self.assertRaises(ValueError):
                Frame(
                    values=Grid.from_rows([[1.0]]),
                    timestamp=1,
                    interval_seconds=3600,
                    variable=variable,
                    unit=unit,
                )

    def test_invalid_axis_direction_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Frame(
                values=Grid.from_rows([[1.0]]),
                timestamp=1,
                interval_seconds=3600,
                variable="precipitation",
                unit="mm",
                latitude_direction="unknown",
            )


if __name__ == "__main__":
    unittest.main()
