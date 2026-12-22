"""Synthetic precipitation demo using the real grid, wind, and advection engine."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from app.provenance import Provenance

from .controller import SimulationController
from .engine.advection import cfl_time_step, grid_velocity, semi_lagrangian
from .engine.frame import Frame
from .engine.grid import Cell, Grid
from .engine.wind import wind_components
from .georeferencing import MapGeoreferencing


@dataclass(frozen=True)
class SyntheticDemo:
    controller: SimulationController
    georeferencing: MapGeoreferencing
    provenance: Provenance
    color_maximum: float


def build_synthetic_demo(
    center_latitude: float = 50.0614,
    center_longitude: float = 19.9366,
    *,
    nrows: int = 9,
    ncols: int = 9,
    dx_m: float = 1_000.0,
    dy_m: float = 1_000.0,
    step_seconds: int = 60,
    time_scale: float = 60.0,
    wind_speed_ms: float = 4.0,
    wind_direction_deg: float = 270.0,
    fetched_at: datetime | None = None,
) -> SyntheticDemo:
    """Build a deterministic local field; no network or random source is used."""
    if (
        isinstance(nrows, bool)
        or not isinstance(nrows, int)
        or nrows < 3
        or isinstance(ncols, bool)
        or not isinstance(ncols, int)
        or ncols < 3
    ):
        raise ValueError("nrows and ncols must be integers of at least 3")
    if (
        isinstance(step_seconds, bool)
        or not isinstance(step_seconds, int)
        or step_seconds <= 0
    ):
        raise ValueError("step_seconds must be a positive integer")

    initial_values = _initial_field(nrows, ncols, dx_m, dy_m)
    color_maximum = max(
        value for row in initial_values.values for value in row if value is not None
    )
    u_ms, v_ms = wind_components(wind_speed_ms, wind_direction_deg)
    velocity_u, velocity_v = grid_velocity(
        u_ms,
        v_ms,
        dx_m,
        dy_m,
        latitude_direction="north_to_south",
        longitude_direction="west_to_east",
    )
    cfl_limit = cfl_time_step(
        abs(u_ms),
        abs(v_ms),
        dx_m,
        dy_m,
        safety=0.5,
    )
    if step_seconds > cfl_limit:
        raise ValueError(
            f"step_seconds exceeds the demo CFL limit of {cfl_limit:.3f} seconds"
        )

    u_grid = Grid.from_rows(
        [[velocity_u] * ncols for _ in range(nrows)],
        dx_m=dx_m,
        dy_m=dy_m,
    )
    v_grid = Grid.from_rows(
        [[velocity_v] * ncols for _ in range(nrows)],
        dx_m=dx_m,
        dy_m=dy_m,
    )

    def stepper(field: Grid, dt: float) -> Grid:
        # Clamping is deliberate in this small demo. Real inflow boundaries need data.
        return semi_lagrangian(field, u_grid, v_grid, dt, outside="clamp")

    initial_frame = Frame(
        values=initial_values,
        timestamp=0,
        interval_seconds=step_seconds,
        variable="precipitation",
        unit="mm",
        latitude_direction="north_to_south",
        longitude_direction="west_to_east",
    )
    controller = SimulationController(
        initial_frame,
        stepper,
        time_scale=time_scale,
    )
    provenance = Provenance(
        endpoint="synthetic://demo",
        model="gaussian-advection-v1",
        run_timestamp=0,
        fetched_at=(
            datetime.now(timezone.utc) if fetched_at is None else fetched_at
        ),
        variable=initial_frame.variable,
        unit=initial_frame.unit,
        interval_seconds=step_seconds,
    )
    return SyntheticDemo(
        controller=controller,
        georeferencing=MapGeoreferencing(center_latitude, center_longitude),
        provenance=provenance,
        color_maximum=color_maximum,
    )


def _initial_field(
    nrows: int,
    ncols: int,
    dx_m: float,
    dy_m: float,
) -> Grid:
    rows: list[tuple[Cell, ...]] = []
    for row in range(nrows):
        output_row: list[Cell] = []
        y = (row - (nrows - 1) / 2.0) / (nrows - 1)
        for col in range(ncols):
            x = (col - (ncols - 1) / 2.0) / (ncols - 1)
            band_y = y - 0.25 * math.sin(x * math.pi)
            band = math.exp(-(band_y * band_y) / 0.08)
            pulse = math.exp(-((x + 0.25) ** 2 + (y - 0.1) ** 2) / 0.18)
            value = round(12.0 * band + 4.0 * pulse, 6)
            output_row.append(0.0 if value < 0.05 else value)
        rows.append(tuple(output_row))

    return Grid.from_rows(rows, dx_m=dx_m, dy_m=dy_m)


def main() -> None:
    """Run three engine steps without GUI, network, or third-party packages."""
    demo = build_synthetic_demo()
    frames = [demo.controller.current_frame]
    for _ in range(3):
        frames.append(demo.controller.step_once())
    for frame in frames:
        values = [
            value
            for row in frame.values.values
            for value in row
            if value is not None
        ]
        print(
            f"t={frame.timestamp:4d}s "
            f"shape={frame.values.shape} "
            f"min={min(values):.3f} "
            f"max={max(values):.3f} "
            f"missing={frame.values.nrows * frame.values.ncols - len(values)}"
        )


if __name__ == "__main__":
    main()
