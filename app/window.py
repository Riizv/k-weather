import tkinter as tk
from tkinter import ttk, messagebox
import threading

from tkintermapview import TkinterMapView

from app.data_fetcher import DataFetcher


class WeatherApp(tk.Tk):
	def __init__(self):
		super().__init__()
		self.title("Pogoda – Open-Meteo")
		self.geometry("980x560")
		self._build_ui()

	def _build_ui(self):
		# Główny kontener: lewa strona parametry + tabela, prawa mapa
		main = ttk.Frame(self)
		main.pack(fill="both", expand=True)

		left = ttk.Frame(main)
		left.pack(side="left", fill="both", expand=True, padx=(10, 5), pady=10)

		right = ttk.Frame(main)
		right.pack(side="right", fill="both", expand=True, padx=(5, 10), pady=10)

		# Panel parametrów
		params = ttk.LabelFrame(left, text="Parametry")
		params.pack(fill="x")

		ttk.Label(params, text="Szerokość (lat):").grid(row=0, column=0, sticky="w", padx=5, pady=2)
		self.lat_entry = ttk.Entry(params, width=10)
		self.lat_entry.insert(0, "50.0614")
		self.lat_entry.grid(row=0, column=1, padx=5)

		ttk.Label(params, text="Długość (lon):").grid(row=0, column=2, sticky="w", padx=5)
		self.lon_entry = ttk.Entry(params, width=10)
		self.lon_entry.insert(0, "19.9366")
		self.lon_entry.grid(row=0, column=3, padx=5)

		ttk.Label(params, text="Dni wstecz:").grid(row=1, column=0, sticky="w", padx=5, pady=2)
		self.days_entry = ttk.Entry(params, width=10)
		self.days_entry.insert(0, "7")
		self.days_entry.grid(row=1, column=1, padx=5)

		self.fetch_button = ttk.Button(params, text="Pobierz dane", command=self.on_fetch)
		self.fetch_button.grid(row=1, column=2, columnspan=2, pady=2)

		# Tabela danych godzinowych
		table_frame = ttk.Frame(left)
		table_frame.pack(fill="both", expand=True, pady=5)

		columns = ("date", "temperature_2m")
		self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
		self.tree.heading("date", text="Data")
		self.tree.heading("temperature_2m", text="Temperatura 2m (°C)")
		self.tree.column("date", width=220)
		self.tree.column("temperature_2m", width=160)

		scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
		self.tree.configure(yscrollcommand=scrollbar.set)
		self.tree.pack(side="left", fill="both", expand=True)
		scrollbar.pack(side="right", fill="y")

		# Mapa OpenStreetMap – kliknięcie ustawia współrzędne w polach
		self.map_widget = TkinterMapView(right, corner_radius=0)
		self.map_widget.pack(fill="both", expand=True)
		self.map_widget.set_position(50.0614, 19.9366)
		self.map_widget.set_zoom(12)
		self.map_widget.add_left_click_map_command(self.on_map_click)
		self.marker = self.map_widget.set_marker(50.0614, 19.9366, text="Wybrana lokalizacja")

		# Pasek statusu
		self.status = ttk.Label(self, text="Gotowy", anchor="w")
		self.status.pack(fill="x", padx=10, pady=(0, 10))

	def on_map_click(self, coordinate_tuple):
		lat, lon = coordinate_tuple
		self.lat_entry.delete(0, "end")
		self.lat_entry.insert(0, f"{lat:.4f}")
		self.lon_entry.delete(0, "end")
		self.lon_entry.insert(0, f"{lon:.4f}")
		self.marker.set_position(lat, lon)
		self.status.config(text=f"Wybrano z mapy: {lat:.4f}, {lon:.4f}")

	def on_fetch(self):
		# Walidacja parametrów (akceptuje przecinek jako separator dziesiętny)
		try:
			latitude = float(self.lat_entry.get().replace(",", "."))
			longitude = float(self.lon_entry.get().replace(",", "."))
			past_days = int(self.days_entry.get())
		except ValueError:
			messagebox.showerror("Błąd", "Nieprawidłowe wartości parametrów.")
			return

		self.fetch_button.config(state="disabled")
		self.status.config(text="Pobieram dane...")

		# Pobieranie w osobnym wątku, żeby nie mrozić okna
		thread = threading.Thread(
			target=self._fetch_in_background,
			args=(latitude, longitude, past_days),
			daemon=True
		)
		thread.start()

	def _fetch_in_background(self, latitude, longitude, past_days):
		# Bez run(), żeby nie printować na konsolę – wywołujemy kroki bezpośrednio
		try:
			fetcher = DataFetcher(
				latitude=latitude,
				longitude=longitude,
				timezone="Europe/Warsaw",
				past_days=past_days
			)
			fetcher.establish_con()
			fetcher.fetch_data()
			dataframe = fetcher.get_hourly_dataframe()
		except Exception as error:
			self.after(0, self._fetch_failed, str(error))
			return
		self.after(0, self._fetch_done, dataframe)

	def _fetch_done(self, dataframe):
		self._fill_table(dataframe)
		self.status.config(text=f"Pobrano {len(dataframe)} wierszy")
		self.fetch_button.config(state="normal")
		# Przesuń znacznik i mapę na aktualnie pobrane współrzędne
		try:
			latitude = float(self.lat_entry.get().replace(",", "."))
			longitude = float(self.lon_entry.get().replace(",", "."))
			self.marker.set_position(latitude, longitude)
			self.map_widget.set_position(latitude, longitude)
		except ValueError:
			pass

	def _fetch_failed(self, error_message):
		self.status.config(text="Błąd pobierania")
		self.fetch_button.config(state="normal")
		messagebox.showerror("Błąd pobierania", error_message)

	def _fill_table(self, dataframe):
		self.tree.delete(*self.tree.get_children())
		for _, row in dataframe.iterrows():
			date = row["date"].strftime("%Y-%m-%d %H:%M")
			self.tree.insert("", "end", values=(date, f"{row['temperature_2m']:.1f}"))

