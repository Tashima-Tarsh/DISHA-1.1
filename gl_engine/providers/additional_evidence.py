"""Additional public scientific and weather evidence adapters."""
from datetime import date
import math
import xml.etree.ElementTree as ET

import requests

from .open_meteo import _coordinates


def _response(session, url, params, timeout=20):
    response = (session or requests).get(url, params=params,
                                         headers={"User-Agent": "DISHA-Research/1.1"}, timeout=timeout)
    response.raise_for_status()
    return response


def nasa_power_hourly(*, latitude, longitude, start_date, end_date, session=None):
    latitude, longitude = _coordinates(latitude, longitude)
    start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    if end < start or (end - start).days > 7:
        raise ValueError("NASA POWER evidence window must be 0-7 days")
    document = _response(session, "https://power.larc.nasa.gov/api/temporal/hourly/point", {
        "parameters": "T2M,RH2M,PRECTOTCORR,WS10M,PS", "community": "RE",
        "longitude": longitude, "latitude": latitude, "start": start.strftime("%Y%m%d"),
        "end": end.strftime("%Y%m%d"), "format": "JSON", "time-standard": "UTC"}).json()
    parameters = document.get("properties", {}).get("parameter", {})
    expected = {"T2M", "RH2M", "PRECTOTCORR", "WS10M", "PS"}
    if set(parameters) != expected:
        raise ValueError("Incomplete NASA POWER weather evidence")
    records = []
    for key, values in parameters.items():
        for timestamp, value in values.items():
            if value == document.get("header", {}).get("fill_value", -999):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Invalid NASA POWER weather value")
            records.append({"parameter": key, "timestamp_utc": timestamp, "value": value})
    return {"status": "WORKING_VERIFIED", "provider": "nasa-power", "count": len(records),
            "records": records, "geometry": document.get("geometry"),
            "evidence_scope": "REANALYSIS_NOT_FORECAST_OR_PITCH_MEASUREMENT",
            "pitch_dew_verified": False, "model_feature_validated": False,
            "source": "https://power.larc.nasa.gov/docs/"}


def search_arxiv(query, *, limit=5, before=None, session=None):
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160:
        raise ValueError("arXiv query must be 2-160 characters")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("arXiv result limit must be 1-20")
    if before is not None:
        from .news_research import search_wikipedia  # keep date parsing explicit
        from datetime import datetime
        cutoff = datetime.fromisoformat(before.replace("Z", "+00:00"))
        if cutoff.tzinfo is None:
            raise ValueError("Literature cutoff requires timezone")
    document = _response(session, "https://export.arxiv.org/api/query", {
        "search_query": "all:" + query, "start": 0, "max_results": limit}).content
    root = ET.fromstring(document)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    records = []
    for entry in root.findall("atom:entry", ns):
        def text(name):
            node = entry.find("atom:" + name, ns)
            return node.text.strip() if node is not None and node.text else None
        published, identifier = text("published"), text("id")
        if before is not None:
            from datetime import datetime
            if datetime.fromisoformat(published.replace("Z", "+00:00")) >= cutoff:
                continue
        records.append({"provider": "arxiv", "id": identifier, "title": text("title"),
                        "published": published, "updated": text("updated"),
                        "authors": [node.text for node in entry.findall("atom:author/atom:name", ns) if node.text],
                        "summary": text("summary"), "doi": next((link.attrib.get("href") for link in entry.findall("atom:link", ns)
                                                                  if link.attrib.get("title") == "doi"), None),
                        "evidence_scope": "LITERATURE_CITATION_NOT_MODEL_VALIDATION"})
    return {"status": "WORKING_VERIFIED", "provider": "arxiv", "count": len(records),
            "records": records, "source": "https://info.arxiv.org/help/api/user-manual.html",
            "does_not_validate_or_promote_models": True}


def rainviewer_metadata(session=None):
    document = _response(session, "https://api.rainviewer.com/public/weather-maps.json", {}, timeout=15).json()
    if document.get("version") != "2.0" or not isinstance(document.get("host"), str):
        raise ValueError("Invalid RainViewer response")
    radar = document.get("radar", {})
    return {"status": "WORKING_VERIFIED", "provider": "rainviewer",
            "host": document["host"], "generated": document.get("generated"),
            "radar_past_count": len(radar.get("past", [])), "radar_nowcast_count": len(radar.get("nowcast", [])),
            "satellite_infrared_count": len(document.get("satellite", {}).get("infrared", [])),
            "records": radar, "source": "https://www.rainviewer.com/api.html",
            "evidence_scope": "RADAR_METADATA_NOT_OBSERVED_VENUE_RAINFALL_OR_FORECAST",
            "pitch_condition_verified": False}
