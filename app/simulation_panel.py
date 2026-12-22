"""Tkinter controls connecting the synthetic demo, controller, and map renderer."""

from __future__ import annotations

import time
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from app.map_overlay import PolygonMap, PrecipitationMapRenderer
from app.timeline import AnimationClock
from simulation.controller import SimulationController
from simulation.demo import SyntheticDemo, build_synthetic_demo

CoordinateProvider = Callable[[], tuple[float, float]]
ErrorHandler = Callable[[str, object], None]
DemoFactory = Callable[..., SyntheticDemo]


class SimulationPanel(ttk.LabelFrame):
    """Own simulation UI state; all widget access stays on the Tk thread."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        map_widget: PolygonMap,
        coordinate_provider: CoordinateProvider,
        error_handler: ErrorHandler,
        demo_factory: DemoFactory = build_synthetic_demo,
    ) -> None:
        super().__init__(master, text="Synthetic simulation")
        self._map_widget = map_widget
        self._coordinate_provider = coordinate_provider
        self._error_handler = error_handler
        self._demo_factory = demo_factory
        self._demo: SyntheticDemo | None = None
        self._renderer: PrecipitationMapRenderer | None = None
        self._rendered_revision = -1
        self._animation_after_id: str | None = None
        self._animation_clock = AnimationClock()
        self._closing = False
        self._build_ui()
        self._update_status()

    def _build_ui(self) -> None:
        controls = ttk.Frame(self)
        controls.pack(fill="x", padx=5, pady=5)
        buttons = (
            ("Load demo", self.load_demo),
            ("Step", self.step_once),
            ("Play", self.play),
            ("Pause", self.pause),
            ("Reset", self.reset),
        )
        for text, command in buttons:
            ttk.Button(controls, text=text, command=command).pack(
                side="left",
                padx=2,
            )
        self._status = ttk.Label(
            self,
            text="No demo loaded",
            anchor="w",
        )
        self._status.pack(fill="x", padx=5, pady=(0, 5))

    def load_demo(self) -> None:
        """Build and draw a new synthetic field at the requested coordinates."""
        if self._closing:
            return
        self._cancel_animation()
        if self._demo is not None:
            self._demo.controller.pause()
        try:
            latitude, longitude = self._coordinate_provider()
            demo = self._demo_factory(latitude, longitude)
            renderer = PrecipitationMapRenderer(
                self._map_widget,
                demo.georeferencing,
                maximum_value=demo.color_maximum,
            )
            if self._renderer is not None:
                self._renderer.clear()
            self._demo = demo
            self._renderer = renderer
            self._rendered_revision = -1
            renderer.fit_to_grid(demo.controller.current_frame)
            self._render_if_needed()
        except Exception as error:
            self.clear()
            self._error_handler("Could not load the synthetic demo.", error)

    def play(self) -> None:
        if self._closing or not self._ensure_demo():
            return
        controller = self._controller
        if controller.playing:
            return
        controller.play()
        if not controller.playing:
            self._update_status()
            return
        self._animation_clock = AnimationClock()
        self._poll_animation()

    def pause(self) -> None:
        if self._demo is not None:
            self._demo.controller.pause()
        self._cancel_animation()
        self._update_status()

    def step_once(self) -> None:
        """Pause and advance exactly one real engine step."""
        if self._closing or not self._ensure_demo():
            return
        self.pause()
        try:
            self._controller.step_once()
            self._render_if_needed()
        except Exception as error:
            self._error_handler("The simulation step failed.", error)
            self._update_status()

    def reset(self) -> None:
        if self._closing or not self._ensure_demo():
            return
        self.pause()
        try:
            self._controller.reset()
            self._animation_clock = AnimationClock()
            self._render_if_needed()
        except Exception as error:
            self._error_handler("Could not reset the simulation.", error)
            self._update_status()

    def advance(self, dt: float) -> int:
        """Advance explicit seconds and redraw only when the frame changed."""
        if self._closing or self._demo is None or self._renderer is None:
            return 0
        steps = self._controller.advance(dt)
        self._render_if_needed()
        return steps

    def clear(self) -> None:
        """Remove the overlay when the selected location or fetch mode changes."""
        self._cancel_animation()
        if self._demo is not None:
            self._demo.controller.pause()
        renderer = self._renderer
        self._demo = None
        self._renderer = None
        self._rendered_revision = -1
        if renderer is not None:
            try:
                renderer.clear()
            except Exception as error:
                self._error_handler("Could not clear the map overlay.", error)
        self._update_status()

    def close(self) -> None:
        self._closing = True
        if self._demo is not None:
            self._demo.controller.pause()
        self._cancel_animation()

    @property
    def _controller(self) -> SimulationController:
        if self._demo is None:
            raise RuntimeError("No synthetic demo is loaded")
        return self._demo.controller

    def _ensure_demo(self) -> bool:
        if self._demo is None:
            self.load_demo()
        return self._demo is not None and self._renderer is not None

    def _poll_animation(self) -> None:
        self._animation_after_id = None
        if (
            self._closing
            or self._demo is None
            or not self._controller.playing
        ):
            return
        try:
            dt = self._animation_clock.delta(time.monotonic())
            self.advance(dt)
        except Exception as error:
            self.pause()
            self._error_handler("The simulation stopped after an error.", error)
            return
        if not self._closing and self._controller.playing:
            self._animation_after_id = self.after(50, self._poll_animation)

    def _render_if_needed(self) -> None:
        if self._demo is None or self._renderer is None:
            return
        controller = self._controller
        if controller.revision == self._rendered_revision:
            return
        self._renderer.render(controller.current_frame)
        self._rendered_revision = controller.revision
        self._update_status()

    def _cancel_animation(self) -> None:
        if self._animation_after_id is not None:
            self.after_cancel(self._animation_after_id)
            self._animation_after_id = None

    def _update_status(self) -> None:
        if self._demo is None:
            text = "No demo loaded. Synthetic data only."
        else:
            controller = self._controller
            state = "playing" if controller.playing else "paused"
            text = (
                f"Synthetic data only | {state} | "
                f"t+{controller.elapsed_seconds}s | "
                f"step {controller.steps_taken}"
            )
        self._status.config(text=text)
