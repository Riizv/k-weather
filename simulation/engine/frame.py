"""Metadata required to interpret a simulation frame."""

from dataclasses import dataclass

from .grid import Grid


@dataclass(frozen=True)
class Frame:
    """A field together with the metadata needed to interpret it."""

    values: Grid
    timestamp: int
    interval_seconds: int
    variable: str
    unit: str
    latitude_direction: str = "south_to_north"
    longitude_direction: str = "west_to_east"
    missing_policy: str = "mask_not_zero"

    def __post_init__(self) -> None:
        if (
            isinstance(self.timestamp, bool)
            or not isinstance(self.timestamp, int)
            or self.timestamp < 0
        ):
            raise ValueError("timestamp must be a non-negative integer")

        if (
            isinstance(self.interval_seconds, bool)
            or not isinstance(self.interval_seconds, int)
            or self.interval_seconds <= 0
        ):
            raise ValueError("interval_seconds must be a positive integer")

        for name in ("variable", "unit"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")

        if self.latitude_direction not in {
            "south_to_north",
            "north_to_south",
        }:
            raise ValueError("unsupported latitude direction")

        if self.longitude_direction not in {
            "west_to_east",
            "east_to_west",
        }:
            raise ValueError("unsupported longitude direction")

        if self.missing_policy != "mask_not_zero":
            raise ValueError("missing values must remain masked, not zero")