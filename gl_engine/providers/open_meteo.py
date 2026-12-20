"""Cutoff-safe Open-Meteo venue weather evidence.

Weather is gridded model evidence, not measured pitch dew. Forecast features
require an explicit published-before cutoff; stitched historical forecasts are
returned for descriptive analysis only, never as pre-match feature evidence.
"""
from datetime import datetime, timezone, timedelta
import math

import requests


VARIABLES = ("temperature_2m", "relative_humidity_2m", "dew_point_2m",
             "precipitation_probability", "precipitation", "rain",
             "wind_speed_10m", "wind_direction_10m", "cloud_cover", "surface_pressure")


def _timestamp(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Explicit ISO timestamp required")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timezone required")
    return parsed.astimezone(timezone.utc)


def _coordinates(latitude, longitude):
    if isinstance(latitude, bool) or isinstance(longitude, bool):
        raise ValueError("Numeric coordinates required")
    latitude, longitude = float(latitude), float(longitude)
    if not math.isfinite(latitude) or not math.isfinite(longitude) or not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("Invalid venue coordinates")
    return latitude, longitude


ARCHIVE_VARIABLES = tuple(key for key in VARIABLES if key != "precipitation_probability")


def _records(document, variables=VARIABLES):
    hourly = document.get("hourly")
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list):
        raise ValueError("Open-Meteo hourly response missing")
    times = hourly["time"]
    if len(times) > 24 * 31:
        raise ValueError("Weather window exceeds bounded research budget")
    for key in variables:
        values = hourly.get(key)
        if not isinstance(values, list) or len(values) != len(times):
            raise ValueError("Incomplete Open-Meteo variable series")
    rows = []
    for index, timestamp in enumerate(times):
        row = {"time_utc": _timestamp(timestamp + "Z").isoformat()}
        for key in variables:
            value = hourly[key][index]
            if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)):
                raise ValueError("Invalid weather measurement")
            row[key] = value
        rows.append(row)
    return {"records": rows, "units": document.get("hourly_units", {}),
            "grid": {"latitude": document.get("latitude"), "longitude": document.get("longitude"),
                     "elevation_m": document.get("elevation")}}


class OpenMeteoAdapter:
    def __init__(self, session=None, timeout=20):
        self.session = session or requests.Session()
        self.timeout = timeout

    def _get(self, url, params, variables=VARIABLES):
        response = self.session.get(url, params=params, timeout=self.timeout,
                                    headers={"User-Agent": "DISHA-Research/1.1"})
        response.raise_for_status()
        document = response.json()
        if not isinstance(document, dict) or document.get("error"):
            raise ValueError("Open-Meteo weather request failed")
        return _records(document, variables)

    def single_run(self, *, latitude, longitude, run, published_before,
                   model="ecmwf_ifs", publication_delay_hours=6):
        """Return only forecasts from a run conservatively available before cutoff.

        The run is initialization, not publication. Six hours is an explicit
        conservative global-model delay; it is not a measured publication time.
        """
        latitude, longitude = _coordinates(latitude, longitude)
        initialized = _timestamp(run)
        cutoff = _timestamp(published_before)
        if model != "ecmwf_ifs" or initialized.hour not in {0, 6, 12, 18} or initialized.minute:
            raise ValueError("Only documented six-hour ECMWF run cycles supported")
        if type(publication_delay_hours) is not int or publication_delay_hours < 6:
            raise ValueError("Global forecast availability delay must be at least six hours")
        available = initialized + timedelta(hours=publication_delay_hours)
        if available >= cutoff:
            raise ValueError("Forecast run was not available before prediction cutoff")
        if initialized < datetime(2024, 3, 14, tzinfo=timezone.utc):
            raise ValueError("Requested ECMWF single-run archive is unavailable")
        params = {"latitude": latitude, "longitude": longitude, "run": initialized.strftime("%Y-%m-%dT%H:%M"),
                  "hourly": ",".join(VARIABLES), "models": model, "timezone": "UTC"}
        result = self._get("https://single-runs-api.open-meteo.com/v1/forecast", params)
        return {**result, "status": "WORKING_VERIFIED", "provider": "open-meteo-single-runs",
                "model": model, "run_initialized_utc": initialized.isoformat(),
                "assumed_available_utc": available.isoformat(), "published_before": cutoff.isoformat(),
                "availability_delay_assumption_hours": publication_delay_hours,
                "forecast_leakage_control": "PUBLICATION_DELAY_CONSERVATIVE_CUTOFF",
                "pitch_dew_verified": False, "model_feature_validated": False,
                "source": "https://open-meteo.com/en/docs/single-runs-api"}

    def historical_forecast(self, *, latitude, longitude, start_date, end_date):
        latitude, longitude = _coordinates(latitude, longitude)
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
        if end < start or (end - start).days > 30:
            raise ValueError("Historical weather window must be 0-30 days")
        result = self._get("https://historical-forecast-api.open-meteo.com/v1/forecast", {
            "latitude": latitude, "longitude": longitude, "start_date": start_date,
            "end_date": end_date, "hourly": ",".join(VARIABLES), "timezone": "UTC"})
        return {**result, "status": "OBSERVED_HISTORICAL_FORECAST_NOT_PREMATCH_FEATURE",
                "provider": "open-meteo-historical-forecast",
                "pitch_dew_verified": False, "model_feature_validated": False,
                "source": "https://open-meteo.com/en/docs/historical-forecast-api"}

    def historical_weather(self, *, latitude, longitude, start_date, end_date):
        """ERA5 reanalysis for retrospective context only; never a prematch input."""
        latitude, longitude = _coordinates(latitude, longitude)
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
        if end < start or (end - start).days > 30:
            raise ValueError("Historical weather window must be 0-30 days")
        result = self._get("https://archive-api.open-meteo.com/v1/archive", {
            "latitude": latitude, "longitude": longitude,
            "start_date": start.isoformat(), "end_date": end.isoformat(),
            "hourly": ",".join(ARCHIVE_VARIABLES), "models": "era5", "timezone": "UTC"
        }, ARCHIVE_VARIABLES)
        return {**result, "status": "HISTORICAL_REANALYSIS_NOT_PREMATCH_FEATURE",
                "provider": "open-meteo-archive", "model": "era5",
                "pitch_dew_verified": False, "model_feature_validated": False,
                "source": "https://open-meteo.com/en/docs/historical-weather-api"}
