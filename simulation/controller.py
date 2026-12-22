"""Deterministic simulation playback, independent of Tkinter and wall time."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace

from .engine.frame import Frame
from .engine.grid import Grid

Stepper = Callable[[Grid, float], Grid]


class SimulationController:
    """Advance one frame with an injected engine step and explicit time deltas."""

    def __init__(
        self,
        initial_frame: Frame,
        stepper: Stepper,
        *,
        time_scale: float = 1.0,
        max_steps: int | None = None,
    ) -> None:
        if not isinstance(initial_frame, Frame):
            raise TypeError("initial_frame must be a Frame")
        if not callable(stepper):
            raise TypeError("stepper must be callable")
        if (
            isinstance(time_scale, bool)
            or not isinstance(time_scale, (int, float))
            or not math.isfinite(time_scale)
            or time_scale <= 0
        ):
            raise ValueError("time_scale must be finite and positive")
        if max_steps is not None and (
            isinstance(max_steps, bool)
            or not isinstance(max_steps, int)
            or max_steps < 0
        ):
            raise ValueError("max_steps must be a non-negative integer or None")

        self._initial_frame = initial_frame
        self._current_frame = initial_frame
        self._stepper = stepper
        self._time_scale = float(time_scale)
        self._max_steps = max_steps
        self._step_seconds = initial_frame.interval_seconds
        self._accumulator = 0.0
        self._steps_taken = 0
        self._revision = 0
        self._playing = False

    @property
    def current_frame(self) -> Frame:
        return self._current_frame

    @property
    def playing(self) -> bool:
        return self._playing

    @property
    def revision(self) -> int:
        """Change this value whenever the GUI needs to redraw the frame."""
        return self._revision

    @property
    def steps_taken(self) -> int:
        return self._steps_taken

    @property
    def elapsed_seconds(self) -> int:
        return self._current_frame.timestamp - self._initial_frame.timestamp

    @property
    def accumulated_seconds(self) -> float:
        """Return the buffered simulation time below one full engine step."""
        return self._accumulator

    def play(self) -> None:
        if self._limit_reached():
            self._playing = False
            return
        self._playing = True

    def pause(self) -> None:
        self._playing = False

    def reset(self) -> None:
        self._playing = False
        self._current_frame = self._initial_frame
        self._accumulator = 0.0
        self._steps_taken = 0
        self._revision += 1

    def step_once(self) -> Frame:
        """Run exactly one engine step, including while paused."""
        self._take_step()
        return self._current_frame

    def advance(self, dt: float) -> int:
        """Consume real seconds and return the number of engine steps taken."""
        if (
            isinstance(dt, bool)
            or not isinstance(dt, (int, float))
            or not math.isfinite(dt)
            or dt < 0
        ):
            raise ValueError("dt must be finite and non-negative")
        if not self._playing or dt == 0:
            return 0

        scaled_dt = dt * self._time_scale
        new_accumulator = self._accumulator + scaled_dt
        if not math.isfinite(new_accumulator):
            raise ValueError("scaled dt must be finite")
        self._accumulator = new_accumulator

        steps = 0
        while self._accumulator >= self._step_seconds:
            if not self._take_step():
                break
            steps += 1
        return steps

    def _limit_reached(self) -> bool:
        return self._max_steps is not None and self._steps_taken >= self._max_steps

    def _take_step(self) -> bool:
        if self._limit_reached():
            self._playing = False
            self._accumulator = 0.0
            return False

        current = self._current_frame
        try:
            values = self._stepper(current.values, float(self._step_seconds))
            self._validate_step_result(values, current.values)
            next_frame = replace(
                current,
                values=values,
                timestamp=current.timestamp + self._step_seconds,
            )
        except Exception:
            self._playing = False
            self._accumulator = 0.0
            raise

        self._current_frame = next_frame
        self._accumulator = max(
            0.0,
            self._accumulator - self._step_seconds,
        )
        self._steps_taken += 1
        self._revision += 1
        if self._limit_reached():
            self._playing = False
            self._accumulator = 0.0
        return True

    @staticmethod
    def _validate_step_result(values: Grid, previous: Grid) -> None:
        if not isinstance(values, Grid):
            raise TypeError("stepper must return a Grid")
        if values.shape != previous.shape:
            raise ValueError("stepper must preserve the grid shape")
        if values.dx_m != previous.dx_m or values.dy_m != previous.dy_m:
            raise ValueError("stepper must preserve the grid spacing")
