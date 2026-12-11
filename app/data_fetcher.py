import openmeteo_requests

import pandas as pd
import requests_cache
from retry_requests import retry

class DataFetcher:
    def __init__(self, latitude, longitude, timezone, past_days=7):
        self.latitude = latitude
        self.longitude = longitude
        self.timezone = timezone
        self.past_days = past_days
        self.url = "https://api.open-meteo.com/v1/forecast"
        self.openmeteo = None
        self.response = None

    # The order of variables in hourly is important to assign them correctly below
    def get_params(self):
        return {
            "latitude": self.latitude,
            "longitude": self.longitude,
            "hourly": "temperature_2m",
            "timezone": self.timezone,
            "past_days": self.past_days,
    }

    def establish_con(self):
        # Setup the Open-Meteo API client with cache and retry on error
        # Z dokumentacji
        cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
        retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
        self.openmeteo = openmeteo_requests.Client(session=retry_session)

    def fetch_data(self):
        responses = self.openmeteo.weather_api(self.url, params=self.get_params())
        self.response = responses[0]
        return self.response

    def print_location_info(self):
        response = self.response
        print(f"Coordinates: {abs(response.Latitude())}°{'S' if response.Latitude() < 0 else 'N'} {abs(response.Longitude())}°{'W' if response.Longitude() < 0 else 'E'}")
        print(f"Elevation: {response.Elevation()} m asl")
        print(f"Timezone: {response.Timezone()}{response.TimezoneAbbreviation()}")
        print(f"Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")

    def get_hourly_dataframe(self):
            # Process hourly data. The order of variables needs to be the same as requested.
            hourly = self.response.Hourly()
            hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()

            hourly_data = {
                "date": pd.date_range(
                    start=pd.to_datetime(hourly.Time(), unit="s", utc=True),
                    end=pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True),
                    freq=pd.Timedelta(seconds=hourly.Interval()),
                    inclusive="left"
                ).tz_convert(self.response.Timezone().decode())
            }
            hourly_data["temperature_2m"] = hourly_temperature_2m
            return pd.DataFrame(data=hourly_data)

    def run(self):
        self.establish_con()
        self.fetch_data()
        self.print_location_info()
        hourly_dataframe = self.get_hourly_dataframe()
        print("\nHourly data\n", hourly_dataframe)
        return hourly_dataframe