"""TkinterMapView adapter for georeferenced precipitation grid cells."""

from __future__ import annotations

import math
from typing import Protocol

from simulation.engine.frame import Frame
from simulation.engine.grid import Cell
from simulation.georeferencing import Coordinate, MapGeoreferencing


class PolygonHandle(Protocol):
    def delete(self) -> None: ...


class PolygonMap(Protocol):
    def set_polygon(
        self,
        position_list: list[Coordinate],
        **kwargs: object,
    ) -> PolygonHandle: ...

    def fit_bounding_box(
        self,
        position_top_left: Coordinate,
        position_bottom_right: Coordinate,
    ) -> None: ...


FillColor = str | None
ColorPair = tuple[FillColor, str]

_PALETTE = (
    ("#eff6ff", "#bfdbfe"),
    ("#dbeafe", "#93c5fd"),
    ("#bfdbfe", "#60a5fa"),
    ("#93c5fd", "#3b82f6"),
    ("#60a5fa", "#2563eb"),
)


def precipitation_colors(value: Cell, maximum_value: float) -> ColorPair:
    """Map missing, zero, and positive precipitation to distinct map colors."""
    if (
        isinstance(maximum_value, bool)
        or not isinstance(maximum_value, (int, float))
        or not math.isfinite(maximum_value)
        or maximum_value <= 0
    ):
        raise ValueError("maximum_value must be finite and positive")
    if value is None:
        return None, "#9ca3af"
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError("precipitation values must be finite numbers or None")
    if value < 0:
        raise ValueError("precipitation values must be non-negative or None")
    if value == 0:
        return None, "#d1d5db"

    ratio = min(value / maximum_value, 1.0)
    index = min(int(ratio * len(_PALETTE)), len(_PALETTE) - 1)
    return _PALETTE[index]


class PrecipitationMapRenderer:
    """Own and redraw only the polygons created by this renderer."""

    def __init__(
        self,
        map_widget: PolygonMap,
        georeferencing: MapGeoreferencing,
        *,
        maximum_value: float,
    ) -> None:
        if not isinstance(georeferencing, MapGeoreferencing):
            raise TypeError("georeferencing must be a MapGeoreferencing")
        precipitation_colors(0.0, maximum_value)
        self._map_widget = map_widget
        self._georeferencing = georeferencing
        self._maximum_value = float(maximum_value)
        self._polygons: list[PolygonHandle] = []

    def render(self, frame: Frame) -> int:
        """Replace the previous overlay and return the number of drawn cells."""
        self._validate_frame(frame)
        grid = frame.values
        cells = []
        for row in range(grid.nrows):
            for col in range(grid.ncols):
                value = grid.values[row][col]
                fill_color, outline_color = precipitation_colors(
                    value,
                    self._maximum_value,
                )
                coordinates = list(
                    self._georeferencing.cell_polygon(grid, row, col)
                )
                cells.append((coordinates, fill_color, outline_color))

        self.clear()
        for coordinates, fill_color, outline_color in cells:
            polygon = self._map_widget.set_polygon(
                coordinates,
                fill_color=fill_color,
                outline_color=outline_color,
                border_width=1,
            )
            self._polygons.append(polygon)
        return len(self._polygons)

    def fit_to_grid(self, frame: Frame) -> None:
        self._validate_frame(frame)
        self._map_widget.fit_bounding_box(*self._georeferencing.bounds(frame.values))

    def clear(self) -> None:
        for polygon in self._polygons:
            polygon.delete()
        self._polygons.clear()

    @staticmethod
    def _validate_frame(frame: Frame) -> None:
        if not isinstance(frame, Frame):
            raise TypeError("frame must be a Frame")
        if frame.variable != "precipitation":
            raise ValueError("this renderer requires a precipitation frame")
        if frame.latitude_direction != "north_to_south":
            raise ValueError("map rows must be ordered north to south")
        if frame.longitude_direction != "west_to_east":
            raise ValueError("map columns must be ordered west to east")
