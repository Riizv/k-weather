"""Local metric grid to latitude/longitude conversion for map overlays."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .engine.grid import Grid

METERS_PER_DEGREE_LATITUDE = 111_320.0
Coordinate = tuple[float, float]


@dataclass(frozen=True)
class MapGeoreferencing:
    """Center a north-to-south, west-to-east grid on a small local area.

    This equirectangular approximation is intended for small demos, not for
    polar regions, antimeridian crossing, or large-domain meteorology.
    """

    center_latitude: float
    center_longitude: float

    def __post_init__(self) -> None:
        values = (self.center_latitude, self.center_longitude)
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in values
        ):
            raise ValueError("center coordinates must be finite numbers")
        if not -90.0 <= self.center_latitude <= 90.0:
            raise ValueError("center latitude must be between -90 and 90")
        if not -180.0 <= self.center_longitude <= 180.0:
            raise ValueError("center longitude must be between -180 and 180")
        if abs(math.cos(math.radians(self.center_latitude))) < 1e-12:
            raise ValueError("local grid conversion is undefined at the poles")

    def cell_center(self, grid: Grid, row: int, col: int) -> Coordinate:
        self._validate_cell(grid, row, col)
        east_m = (col - (grid.ncols - 1) / 2.0) * grid.dx_m
        north_m = ((grid.nrows - 1) / 2.0 - row) * grid.dy_m
        return self._to_coordinate(east_m, north_m)

    def cell_polygon(self, grid: Grid, row: int, col: int) -> tuple[Coordinate, ...]:
        """Return cell corners in northwest, northeast, southeast, southwest order."""
        self._validate_cell(grid, row, col)
        center_east_m = (col - (grid.ncols - 1) / 2.0) * grid.dx_m
        center_north_m = ((grid.nrows - 1) / 2.0 - row) * grid.dy_m
        half_width_m = grid.dx_m / 2.0
        half_height_m = grid.dy_m / 2.0
        return (
            self._to_coordinate(
                center_east_m - half_width_m,
                center_north_m + half_height_m,
            ),
            self._to_coordinate(
                center_east_m + half_width_m,
                center_north_m + half_height_m,
            ),
            self._to_coordinate(
                center_east_m + half_width_m,
                center_north_m - half_height_m,
            ),
            self._to_coordinate(
                center_east_m - half_width_m,
                center_north_m - half_height_m,
            ),
        )

    def bounds(self, grid: Grid) -> tuple[Coordinate, Coordinate]:
        """Return the top-left and bottom-right corners of the whole grid."""
        west_m = -grid.ncols * grid.dx_m / 2.0
        east_m = grid.ncols * grid.dx_m / 2.0
        north_m = grid.nrows * grid.dy_m / 2.0
        south_m = -grid.nrows * grid.dy_m / 2.0
        return (
            self._to_coordinate(west_m, north_m),
            self._to_coordinate(east_m, south_m),
        )

    def _to_coordinate(self, east_m: float, north_m: float) -> Coordinate:
        latitude = self.center_latitude + north_m / METERS_PER_DEGREE_LATITUDE
        longitude_scale = METERS_PER_DEGREE_LATITUDE * math.cos(
            math.radians(self.center_latitude)
        )
        longitude = self.center_longitude + east_m / longitude_scale
        if not -90.0 <= latitude <= 90.0:
            raise ValueError("grid extends beyond a latitude limit")
        if not -180.0 <= longitude <= 180.0:
            raise ValueError("grid extends beyond a longitude limit")
        return latitude, longitude

    @staticmethod
    def _validate_cell(grid: Grid, row: int, col: int) -> None:
        if (
            isinstance(row, bool)
            or not isinstance(row, int)
            or isinstance(col, bool)
            or not isinstance(col, int)
        ):
            raise TypeError("row and col must be integers")
        if not 0 <= row < grid.nrows or not 0 <= col < grid.ncols:
            raise IndexError("cell is outside the grid")
