from app.data_fetcher import DataFetcher
from app.window import WeatherApp

if __name__ == "__main__":
	fetcher = DataFetcher(latitude=50.0614, longitude=19.9366, timezone="Europe/Berlin", past_days=7)
	hourly_dataframe = fetcher.run()
	app = WeatherApp()
	app.mainloop()
