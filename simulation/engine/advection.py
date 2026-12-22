from __future__ import annotations

import math
from collections.abc import Callable

from .grid import Cell, Grid, sample_bilinear


def grid_velocity(
    u_ms: float,
    v_ms: float,
    dx_m: float,
    dy_m: float,
    *,
    latitude_direction: str = "south_to_north",
    longitude_direction: str = "west_to_east",
) -> tuple[float, float]:
    """Convert eastward/northward m/s into column/row coordinates per second."""
    values = (u_ms, v_ms, dx_m, dy_m)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("velocity and grid spacing must be finite")

    if dx_m <= 0 or dy_m <= 0:
        raise ValueError("grid spacing must be positive")

    if latitude_direction not in {"south_to_north", "north_to_south"}:
        raise ValueError("unsupported latitude direction")

    if longitude_direction not in {"west_to_east", "east_to_west"}:
        raise ValueError("unsupported longitude direction")

    x_sign = 1.0 if longitude_direction == "west_to_east" else -1.0
    y_sign = 1.0 if latitude_direction == "south_to_north" else -1.0

    return x_sign * u_ms / dx_m, y_sign * v_ms / dy_m


def cfl_time_step(
    max_abs_u: float,
    max_abs_v: float,
    dx_m: float,
    dy_m: float,
    *,
    safety: float = 0.5,
) -> float:
    values = (max_abs_u, max_abs_v, dx_m, dy_m, safety)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("CFL inputs must be finite")

    if max_abs_u < 0 or max_abs_v < 0:
        raise ValueError("speed magnitudes must be non-negative")

    if dx_m <= 0 or dy_m <= 0:
        raise ValueError("grid spacing must be positive")

    if not 0.0 < safety <= 1.0:
        raise ValueError("safety must be in (0, 1]")

    rate = max_abs_u / dx_m + max_abs_v / dy_m
    return math.inf if rate == 0.0 else safety / rate


WindFunction = Callable[[float, float, float], tuple[float, float]]


def rk2_step(
    x: float,
    y: float,
    t: float,
    dt: float,
    wind: WindFunction,
) -> tuple[float, float]:
    """Advance one explicit midpoint step."""
    u1, v1 = wind(x, y, t)

    mid_x = x + 0.5 * dt * u1
    mid_y = y + 0.5 * dt * v1

    u2, v2 = wind(mid_x, mid_y, t + 0.5 * dt)

    return x + dt * u2, y + dt * v2


def semi_lagrangian(
    field: Grid,
    u: Grid,
    v: Grid,
    dt: float,
    *,
    outside: str = "error",
) -> Grid:
    """Advect with velocities expressed in columns/second and rows/second."""
    if field.shape != u.shape or field.shape != v.shape:
        raise ValueError(
            "field and velocity grids must have the same shape"
        )

    if not math.isfinite(dt) or dt < 0:
        raise ValueError("dt must be finite and non-negative")

    rows: list[tuple[Cell, ...]] = []

    for row in range(field.nrows):
        output_row: list[Cell] = []

        for col in range(field.ncols):
            velocity_u = u.values[row][col]
            velocity_v = v.values[row][col]

            if velocity_u is None or velocity_v is None:
                output_row.append(None)
                continue

            source_x = col - velocity_u * dt
            source_y = row - velocity_v * dt

            output_row.append(
                sample_bilinear(
                    field,
                    source_x,
                    source_y,
                    outside=outside,
                )
            )

        rows.append(tuple(output_row))

    return Grid(tuple(rows), field.dx_m, field.dy_m)