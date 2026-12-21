from copy import error

import math
from typing import Any
import pandas as pd

HOURLY_VARIABLES = (
    "temperature_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
)
DEFAULT_URL = "https://api.open-meteo.com/v1/forecast"

def validate_params(latitude: float, longtitude: float, past_days: int) -> None:
     coordinates = (latitude, longtitude)
     if any(
          isinstance(value, bool) 
          or not isinstance(value, (int, float))
          or not math.isfinite(value)
          for value in coordinates
     ):
          raise ValueError("Latitude and longitude must be finite numbers!!!!!!!!")
     if not -90 <= latitude <= 90:
          raise ValueError("Latitude must be between -90 and 90 degrees.")
     if not -180 <= longtitude <= 180:
          raise ValueError("Longitude must be between -180 and 180 degrees.")
     if isinstance(past_days, bool) or not isinstance(past_days, int):
          raise ValueError("Past days must be a integer.")
     if not 0 <= past_days <= 92:
          raise ValueError("Past days must be between 0 and 92.")

def build_params(latitude: float, longitude: float, timezone: str, past_days: int) -> dict[str, object]:
    validate_params(latitude, longitude, past_days)
    if not isinstance(timezone, str) or not timezone.strip():
        raise ValueError("STimezone can't be empty.")
    return {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": list(HOURLY_VARIABLES),
        "wind_speed_unit": "ms",
        "timezone": timezone,
        "past_days": past_days,
    }

def _response_timezone(response: Any) -> str:
    value = response.Timezone()
    if isinstance(value, bytes):
         value = value.decode("utf-8")
    if not isinstance(value, str) or not value:
        raise ValueError("Timezone value is invalid.")
    return value

def dataframe_from_response(
    response: Any,
    variable_names: tuple[str, ...] = HOURLY_VARIABLES,
) -> pd.DataFrame:
    """Decode one SDK response without mutable response state."""
    if (
        not variable_names
        or any(
            not isinstance(name, str) or not name.strip()
            for name in variable_names
        )
        or len(set(variable_names)) != len(variable_names)
    ):
        raise ValueError("Variable names must be non-empty and unique.")

    hourly = response.Hourly()
    if hourly is None:
        raise ValueError("Hourly data is missing from the response.")

    interval = hourly.Interval()
    if (
        isinstance(interval, bool)
        or not isinstance(interval, (int, float))
        or not math.isfinite(interval)
        or interval <= 0
    ):
        raise ValueError("The response contains an invalid time interval.")

    start = pd.to_datetime(hourly.Time(), unit="s", utc=True)
    end = pd.to_datetime(hourly.TimeEnd(), unit="s", utc=True)
    if end <= start:
        raise ValueError("The response contains an empty time range.")

    dates = pd.date_range(
        start=start,
        end=end,
        freq=pd.Timedelta(seconds=interval),
        inclusive="left",
    ).tz_convert(_response_timezone(response))

    data: dict[str, object] = {"date": dates}

    for index, name in enumerate(variable_names):
        try:
            variable = hourly.Variables(index)
        except (IndexError, TypeError) as error:
            raise ValueError(
                f"Variable '{name}' is missing from the response."
            ) from error

        if variable is None:
            raise ValueError(
                f"Variable '{name}' is missing from the response."
            )

        values = variable.ValuesAsNumpy()
        if len(values) != len(dates):
            raise ValueError(
                f"The number of values for variable '{name}' "
                "does not match the time axis."
            )

        data[name] = values

    return pd.DataFrame(data=data)


def fetch_response(client: Any, url: str, params: dict[str, object]) -> Any:
    """Fetch exactly one response for the explicitly single-point adapter."""
    responses = client.weather_api(url, params=params)
    if len(responses) != 1:
        raise ValueError("This function expects exactly one response, but received multiple.")
    return responses[0]

class DataFetcher:
    def __init__(self, latitude, longitude, past_days=7):
        self.latitude = latitude
        self.longitude = longitude
        self.timezone = "Europe/Berlin"  # Default timezone
        self.past_days = past_days
        self.url = DEFAULT_URL
        self.openmeteo = None
        self.response = None

    # The order of variables in hourly is important to assign them correctly below
    def get_params(
            self,
            latitude: float,
            longitude: float,
            past_days: int = 7,
        ) -> dict[str, object]:
            return build_params(
                latitude,
                longitude,
                self.timezone,
                past_days,
            )

    def establish_con(self):
        # Setup the Open-Meteo API client with cache and retry on error
        """Create the official client only when no injected client exists."""
        if self.openmeteo is not None:
            return

        import openmeteo_requests
        import requests_cache
        from retry_requests import retry

        cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
        retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
        self.openmeteo = openmeteo_requests.Client(session=retry_session)

    def fetch_hourly(
        self,
        latitude: float,
        longitude: float,
        past_days: int = 7,
    ) -> pd.DataFrame:
        """Fetch and decode one point without storing the last response."""
        params = self.get_params(latitude, longitude, past_days)
        self.establish_con()

        response = fetch_response(
            self.openmeteo,
            self.url,
            params,
        )
        return dataframe_from_response(response)

    # Test usage only
    def print_location_info(self):
        response = self.response
        print(f"Coordinates: {abs(response.Latitude())}°{'S' if response.Latitude() < 0 else 'N'} {abs(response.Longitude())}°{'W' if response.Longitude() < 0 else 'E'}")
        print(f"Elevation: {response.Elevation()} m asl")
        print(f"Timezone: {response.Timezone()}{response.TimezoneAbbreviation()}")
        print(f"Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")
