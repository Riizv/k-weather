# from functools import partial

# from app.data_fetcher import DataFetcher
# from app.window import WeatherApp

# if __name__ == "__main__":
# 	fetcher = DataFetcher(latitude=50.0614, longitude=19.9366, past_days=7)
# 	fetcher_factory = partial(DataFetcher, timezone="Europe/Warsaw")
# 	app = WeatherApp(fetcher_factory=fetcher_factory)
# 	app = WeatherApp()
# 	app.mainloop()
from functools import partial

from app.data_fetcher import DataFetcher
from app.window import WeatherApp


def main() -> None:
    
    fetcher_factory = partial(DataFetcher, latitude=50.0614, longitude=19.9366, past_days=7)
    app = WeatherApp(fetcher_factory=fetcher_factory)
    app.mainloop()


if __name__ == "__main__":
    main()
