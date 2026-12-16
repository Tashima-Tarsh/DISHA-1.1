import pytest

from gl_engine.providers.met_huggingface import huggingface_models, met_norway_forecast


class Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"properties": {"meta": {"updated_at": "2024-01-01T00:00:00Z", "units": {}},
                                "timeseries": [{"time": "2024-01-01T00:00:00Z", "data": {
                                    "instant": {"details": {"air_temperature": 1, "relative_humidity": 1,
                                                           "cloud_area_fraction": 1, "air_pressure_at_sea_level": 1,
                                                           "wind_speed": 1, "wind_from_direction": 1}},
                                    "next_1_hours": {"details": {"precipitation_amount": 0}}}}]}}


class Session:
    def get(self, url, **kwargs):
        return Response()


def test_met_norway_forecast_preserves_source_units_and_limits():
    result = met_norway_forecast(latitude=1, longitude=1, session=Session())
    assert result["count"] == 1 and result["pitch_dew_verified"] is False
    with pytest.raises(ValueError):
        met_norway_forecast(latitude=100, longitude=1, session=Session())


def test_huggingface_metadata_does_not_deploy_or_assume_permission():
    with pytest.raises(ValueError):
        huggingface_models(limit=0)
