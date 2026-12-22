"""Provenance contract for reproducible simulation experiments."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Provenance:
    """Identify the model run and meaning of every stored frame."""

    endpoint: str
    model: str
    run_timestamp: int
    fetched_at: datetime
    variable: str
    unit: str
    interval_seconds: int

    def __post_init__(self) -> None:
        for name in ("endpoint", "model", "variable", "unit"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")

        if (
            isinstance(self.run_timestamp, bool)
            or not isinstance(self.run_timestamp, int)
            or self.run_timestamp < 0
        ):
            raise ValueError("run_timestamp must be a non-negative integer")

        if (
            not isinstance(self.fetched_at, datetime)
            or self.fetched_at.utcoffset() is None
        ):
            raise ValueError("fetched_at must be timezone-aware")

        if (
            isinstance(self.interval_seconds, bool)
            or not isinstance(self.interval_seconds, int)
            or self.interval_seconds <= 0
        ):
            raise ValueError("interval_seconds must be a positive integer")