from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

Cell = float | None


@dataclass(frozen=True)
class Grid:
    """Row-major grid. x is the column coordinate and y is the row coordinate."""

    values: tuple[tuple[Cell, ...], ...]
    dx_m: float = 1.0
    dy_m: float = 1.0

    def __post_init__(self) -> None:
        if not self.values or not self.values[0]:
            raise ValueError("grid must not be empty")

        width = len(self.values[0])
        if any(len(row) != width for row in self.values):
            raise ValueError("grid rows must have equal length")

        for row in self.values:
            for value in row:
                if value is None:
                    continue
                if isinstance(value, bool) or not isinstance(
                    value, (int, float)
                ):
                    raise ValueError("cells must be finite numbers or None")
                if not math.isfinite(value):
                    raise ValueError("cells must be finite numbers or None")

        if not math.isfinite(self.dx_m) or self.dx_m <= 0:
            raise ValueError("dx_m must be positive and finite")
        if not math.isfinite(self.dy_m) or self.dy_m <= 0:
            raise ValueError("dy_m must be positive and finite")

    @classmethod
    def from_rows(
        cls,
        rows: Iterable[Iterable[Cell]],
        *,
        dx_m: float = 1.0,
        dy_m: float = 1.0,
    ) -> Grid:
        return cls(tuple(tuple(row) for row in rows), dx_m, dy_m)

    @property
    def nrows(self) -> int:
        return len(self.values)

    @property
    def ncols(self) -> int:
        return len(self.values[0])

    @property
    def shape(self) -> tuple[int, int]:
        return self.nrows, self.ncols


def sample_bilinear(
    grid: Grid,
    x: float,
    y: float,
    *,
    outside: str = "error",
) -> Cell:
    """Sample at fractional column/row coordinates without epsilon clamping."""
    if outside not in {"error", "clamp"}:
        raise ValueError("outside must be 'error' or 'clamp'")
    if not math.isfinite(x) or not math.isfinite(y):
        raise ValueError("sample coordinates must be finite")

    max_x = grid.ncols - 1
    max_y = grid.nrows - 1

    if outside == "clamp":
        x = min(max(x, 0.0), float(max_x))
        y = min(max(y, 0.0), float(max_y))
    elif not (0.0 <= x <= max_x and 0.0 <= y <= max_y):
        raise ValueError("sample point is outside the grid")

    x0 = math.floor(x)
    y0 = math.floor(y)
    x1 = min(x0 + 1, max_x)
    y1 = min(y0 + 1, max_y)
    tx = x - x0
    ty = y - y0

    weighted_cells = (
        (grid.values[y0][x0], (1.0 - tx) * (1.0 - ty)),
        (grid.values[y0][x1], tx * (1.0 - ty)),
        (grid.values[y1][x0], (1.0 - tx) * ty),
        (grid.values[y1][x1], tx * ty),
    )

    result = 0.0
    for value, weight in weighted_cells:
        if weight == 0.0:
            continue
        if value is None:
            return None
        result += value * weight

    return result