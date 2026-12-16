import pytest

from gl_engine.providers.open_meteo import OpenMeteoAdapter, VARIABLES


class Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"latitude": -31.95, "longitude": 115.9, "elevation": 4,
                "hourly_units": {"temperature_2m": "°C"},
                "hourly": {"time": ["2024-06-01T06:00"],
                           **{key: [None if key == "precipitation_probability" else 1] for key in VARIABLES}}}


class Session:
    def get(self, url, **kwargs):
        assert kwargs["params"]["models"] == "ecmwf_ifs"
        return Response()


def test_single_run_requires_actual_publication_delay_and_preserves_nulls():
    adapter = OpenMeteoAdapter(session=Session())
    result = adapter.single_run(latitude=-31.95, longitude=115.9, run="2024-06-01T00:00Z",
                                published_before="2024-06-01T07:00Z")
    assert result["records"][0]["precipitation_probability"] is None
    assert result["pitch_dew_verified"] is False
    assert result["model_feature_validated"] is False
    with pytest.raises(ValueError, match="not available"):
        adapter.single_run(latitude=-31.95, longitude=115.9, run="2024-06-01T00:00Z",
                           published_before="2024-06-01T06:00Z")
    with pytest.raises(ValueError, match="unavailable"):
        adapter.single_run(latitude=-31.95, longitude=115.9, run="2024-01-01T00:00Z",
                           published_before="2024-06-01T07:00Z")


def test_coordinates_and_historical_window_fail_closed():
    adapter = OpenMeteoAdapter(session=Session())
    with pytest.raises(ValueError):
        adapter.historical_forecast(latitude=100, longitude=1, start_date="2024-01-01", end_date="2024-01-02")
    with pytest.raises(ValueError):
        adapter.historical_forecast(latitude=1, longitude=1, start_date="2024-01-02", end_date="2024-01-01")
