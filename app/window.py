"""Tkinter window for fetching and displaying Open-Meteo data."""

import logging
import queue
import threading
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

import pandas as pd
from tkintermapview import TkinterMapView

from app.data_fetcher import DataFetcher, validate_params
from app.simulation_panel import SimulationPanel

logger = logging.getLogger(__name__)

FetchEvent = tuple[str, tuple[float, float, object]]


def fetch_in_background(
    fetcher_factory: Callable[[], DataFetcher],
    latitude: float,
    longitude: float,
    past_days: int,
    events: queue.Queue[FetchEvent],
) -> None:
    """Run blocking work without touching Tk widgets."""
    try:
        fetcher = fetcher_factory()
        dataframe = fetcher.fetch_hourly(
            latitude,
            longitude,
            past_days,
        )
    except Exception as error:
        events.put(("error", (latitude, longitude, error)))
    else:
        events.put(("done", (latitude, longitude, dataframe)))


class WeatherApp(tk.Tk):
    """Main application window."""

    def __init__(
        self,
        fetcher_factory: Callable[[], DataFetcher],
    ) -> None:
        super().__init__()
        self.title("Weather - Open-Meteo")
        self.geometry("980x640")

        self.fetcher_factory = fetcher_factory
        self._events: queue.Queue[FetchEvent] = queue.Queue()
        self._busy = False
        self._closing = False
        self._poll_id: str | None = None

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_id = self.after(100, self._poll_events)

    def _build_ui(self) -> None:
        """Build the original parameter, table, map and status layout."""
        main = ttk.Frame(self)
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main)
        left.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(10, 5),
            pady=10,
        )

        right = ttk.Frame(main)
        right.pack(
            side="right",
            fill="both",
            expand=True,
            padx=(5, 10),
            pady=10,
        )

        params = ttk.LabelFrame(left, text="Parameters")
        params.pack(fill="x")

        ttk.Label(params, text="Latitude (lat):").grid(
            row=0,
            column=0,
            sticky="w",
            padx=5,
            pady=2,
        )
        self.lat_entry = ttk.Entry(params, width=10)
        self.lat_entry.insert(0, "50.0614")
        self.lat_entry.grid(row=0, column=1, padx=5)

        ttk.Label(params, text="Longitude (lon):").grid(
            row=0,
            column=2,
            sticky="w",
            padx=5,
        )
        self.lon_entry = ttk.Entry(params, width=10)
        self.lon_entry.insert(0, "19.9366")
        self.lon_entry.grid(row=0, column=3, padx=5)

        ttk.Label(params, text="Days back:").grid(
            row=1,
            column=0,
            sticky="w",
            padx=5,
            pady=2,
        )
        self.days_entry = ttk.Entry(params, width=10)
        self.days_entry.insert(0, "7")
        self.days_entry.grid(row=1, column=1, padx=5)

        self.fetch_button = ttk.Button(
            params,
            text="Fetch data",
            command=self.on_fetch,
        )
        self.fetch_button.grid(row=1, column=2, columnspan=2, pady=2)

        table_frame = ttk.Frame(left)
        table_frame.pack(fill="both", expand=True, pady=5)

        columns = ("date", "temperature_2m")
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
        )
        self.tree.heading("date", text="Date")
        self.tree.heading("temperature_2m", text="Temperature 2m (°C)")
        self.tree.column("date", width=220)
        self.tree.column("temperature_2m", width=160)

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.tree.yview,
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.map_widget = TkinterMapView(right, corner_radius=0)
        self.map_widget.set_position(50.0614, 19.9366)
        self.map_widget.set_zoom(12)
        self.map_widget.add_left_click_map_command(self.on_map_click)
        self.marker = self.map_widget.set_marker(
            50.0614,
            19.9366,
            text="Selected location",
        )
        self.simulation_panel = SimulationPanel(
            right,
            map_widget=self.map_widget,
            coordinate_provider=self._read_coordinates,
            error_handler=self._show_error,
        )
        self.simulation_panel.pack(fill="x", pady=(0, 5))
        self.map_widget.pack(fill="both", expand=True)

        self.status = ttk.Label(self, text="Ready", anchor="w")
        self.status.pack(fill="x", padx=10, pady=(0, 10))

    def _read_coordinates(self) -> tuple[float, float]:
        try:
            latitude = float(self.lat_entry.get().replace(",", "."))
            longitude = float(self.lon_entry.get().replace(",", "."))
        except ValueError as error:
            raise ValueError("Enter valid coordinates.") from error
        validate_params(latitude, longitude, 0)
        return latitude, longitude

    def _read_parameters(self) -> tuple[float, float, int]:
        latitude, longitude = self._read_coordinates()
        try:
            past_days = int(self.days_entry.get())
        except ValueError as error:
            raise ValueError("Enter a whole number of days.") from error
        validate_params(latitude, longitude, past_days)
        return latitude, longitude, past_days

    def on_map_click(
        self,
        coordinate_tuple: tuple[float, float],
    ) -> None:
        if self._busy:
            return

        self.simulation_panel.clear()
        latitude, longitude = coordinate_tuple
        self.lat_entry.delete(0, "end")
        self.lat_entry.insert(0, f"{latitude:.4f}")
        self.lon_entry.delete(0, "end")
        self.lon_entry.insert(0, f"{longitude:.4f}")
        self.marker.set_position(latitude, longitude)
        self.status.config(
            text=f"Selected on the map: {latitude:.4f}, {longitude:.4f}"
        )

    def on_fetch(self) -> None:
        if self._busy:
            return

        try:
            latitude, longitude, past_days = self._read_parameters()
        except ValueError as error:
            messagebox.showerror("Parameter error", str(error))
            return

        self.simulation_panel.clear()
        self._set_busy(True)
        self.status.config(text="Fetching data...")
        try:
            threading.Thread(
                target=fetch_in_background,
                args=(
                    self.fetcher_factory,
                    latitude,
                    longitude,
                    past_days,
                    self._events,
                ),
                daemon=True,
            ).start()
        except Exception as error:
            self._set_busy(False)
            self.status.config(text="Fetch error")
            self._show_error("Could not start the fetch worker.", error)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.fetch_button.config(state=state)
        for entry in (self.lat_entry, self.lon_entry, self.days_entry):
            entry.config(state=state)

    def _poll_events(self) -> None:
        self._poll_id = None
        if self._closing:
            return

        try:
            while True:
                kind, (latitude, longitude, value) = (
                    self._events.get_nowait()
                )
                if kind == "done":
                    self._fetch_done(latitude, longitude, value)
                else:
                    self._fetch_failed(latitude, longitude, value)
        except queue.Empty:
            pass

        if not self._closing:
            self._poll_id = self.after(100, self._poll_events)

    def _fetch_done(
        self,
        latitude: float,
        longitude: float,
        value: object,
    ) -> None:
        dataframe = value
        try:
            self._fill_table(dataframe)
            self.marker.set_position(latitude, longitude)
            self.map_widget.set_position(latitude, longitude)
            message = (
                f"Fetched {len(dataframe)} rows"
                if not dataframe.empty
                else "No data for the selected period"
            )
            self.status.config(text=message)
        except Exception as error:
            self._show_error(
                "Could not display the fetched data.",
                error,
            )
        finally:
            self._set_busy(False)

    def _fetch_failed(
        self,
        latitude: float,
        longitude: float,
        value: object,
    ) -> None:
        error = value
        self.status.config(text="Fetch error")
        try:
            self._show_error(
                "Could not fetch or read the data. Please try again.",
                error,
            )
        finally:
            self._set_busy(False)

    def _show_error(self, message: str, error: object) -> None:
        logger.error(
            "Weather operation failed",
            exc_info=(
                type(error),
                error,
                getattr(error, "__traceback__", None),
            ),
        )
        messagebox.showerror("Error", message)

    def _fill_table(self, dataframe: pd.DataFrame) -> None:
        self.tree.delete(*self.tree.get_children())

        required = {"date", "temperature_2m"}
        missing = required.difference(dataframe.columns)
        if missing:
            raise ValueError(
                f"Missing required columns: {', '.join(sorted(missing))}"
            )

        for _, row in dataframe.iterrows():
            date = row["date"]
            temperature = row["temperature_2m"]
            date_text = (
                "missing"
                if pd.isna(date)
                else pd.Timestamp(date).strftime("%Y-%m-%d %H:%M")
            )
            temperature_text = (
                "missing"
                if pd.isna(temperature)
                else f"{temperature:.1f}"
            )
            self.tree.insert(
                "",
                "end",
                values=(date_text, temperature_text),
            )

    def _on_close(self) -> None:
        self._closing = True
        self.simulation_panel.close()
        if self._poll_id is not None:
            self.after_cancel(self._poll_id)
            self._poll_id = None
        self.destroy()