import unittest
from datetime import datetime, timezone

from app.provenance import Provenance


def valid_provenance() -> Provenance:
    return Provenance(
        endpoint="https://api.open-meteo.com/v1/forecast",
        model="best_match",
        run_timestamp=1_700_000_000,
        fetched_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        variable="precipitation",
        unit="mm",
        interval_seconds=3600,
    )


class ProvenanceTests(unittest.TestCase):
    def test_valid_provenance(self) -> None:
        self.assertEqual(valid_provenance().model, "best_match")

    def test_naive_fetch_time_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Provenance(
                endpoint="endpoint",
                model="model",
                run_timestamp=1,
                fetched_at=datetime(2026, 1, 1),
                variable="precipitation",
                unit="mm",
                interval_seconds=3600,
            )

    def test_invalid_interval_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Provenance(
                endpoint="endpoint",
                model="model",
                run_timestamp=1,
                fetched_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                variable="precipitation",
                unit="mm",
                interval_seconds=0,
            )


if __name__ == "__main__":
    unittest.main()
