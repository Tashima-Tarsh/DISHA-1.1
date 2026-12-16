"""Public MET Norway forecast and Hugging Face model metadata."""
import math
import requests

from .open_meteo import _coordinates


def met_norway_forecast(*, latitude, longitude, session=None):
    latitude, longitude = _coordinates(latitude, longitude)
    response = (session or requests).get("https://api.met.no/weatherapi/locationforecast/2.0/compact",
                                        params={"lat": latitude, "lon": longitude},
                                        headers={"User-Agent": "DISHA-Research/1.1"}, timeout=20)
    response.raise_for_status()
    document = response.json()
    properties = document.get("properties", {})
    rows = properties.get("timeseries")
    if not isinstance(rows, list) or not rows:
        raise ValueError("MET Norway forecast has no hourly records")
    required = {"air_temperature", "relative_humidity", "cloud_area_fraction",
                "air_pressure_at_sea_level", "wind_speed", "wind_from_direction"}
    records = []
    for row in rows[:240]:
        details = row.get("data", {}).get("instant", {}).get("details", {})
        if not isinstance(row.get("time"), str) or not required <= details.keys():
            raise ValueError("Incomplete MET Norway forecast record")
        if any(isinstance(details[key], bool) or not isinstance(details[key], (int, float))
               or not math.isfinite(details[key]) for key in required):
            raise ValueError("Invalid MET Norway forecast values")
        records.append({"time_utc": row["time"], **{key: details[key] for key in required},
                        "precipitation_next_hour_mm": row.get("data", {}).get("next_1_hours", {}).get("details", {}).get("precipitation_amount"),
                        "precipitation_next_six_hours_mm": row.get("data", {}).get("next_6_hours", {}).get("details", {}).get("precipitation_amount")})
    return {"status": "WORKING_VERIFIED", "provider": "met-norway", "count": len(records),
            "records": records, "updated_at": properties.get("meta", {}).get("updated_at"),
            "units": properties.get("meta", {}).get("units", {}),
            "pitch_dew_verified": False, "model_feature_validated": False,
            "source": "https://api.met.no/weatherapi/documentation"}


def huggingface_models(query="cricket", *, limit=5, session=None):
    if not isinstance(query, str) or not 2 <= len(query) <= 120:
        raise ValueError("Hugging Face search must be 2-120 characters")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Model metadata limit must be 1-20")
    response = (session or requests).get("https://huggingface.co/api/models", params={
        "search": query, "limit": limit, "sort": "downloads", "direction": -1},
        headers={"User-Agent": "DISHA-Research/1.1"}, timeout=20)
    response.raise_for_status()
    rows = response.json()
    if not isinstance(rows, list):
        raise ValueError("Invalid Hugging Face model response")
    records = []
    for row in rows:
        if not isinstance(row.get("id"), str):
            continue
        licences = [tag.split(":", 1)[1] for tag in row.get("tags", []) if tag.startswith("license:")]
        records.append({"provider": "huggingface", "id": row["id"],
                        "url": "https://huggingface.co/" + row["id"],
                        "downloads": row.get("downloads"), "likes": row.get("likes"),
                        "created_at": row.get("createdAt"), "pipeline_tag": row.get("pipeline_tag"),
                        "declared_licenses": licences,
                        "permission_review_required": not licences or licences != ["apache-2.0"],
                        "downloaded": False, "executed": False, "deployed": False})
    return {"status": "WORKING_VERIFIED", "provider": "huggingface", "count": len(records),
            "records": records, "source": "https://github.com/huggingface/huggingface_hub",
            "scope": "MODEL_METADATA_ONLY_NOT_MODEL_VALIDATION_OR_DEPLOYMENT"}
