"""Regression tests for stale defaults in the legacy match metadata API."""
from types import SimpleNamespace

from gl_engine import universal_engine
from gl_engine.routes.matches import get_current_match


def _match(monkeypatch, venue, match_format="ODI"):
    match = {"name": "Test fixture", "format": match_format,
             "status": "USER SUPPLIED", "venue": venue}
    engine = SimpleNamespace(get_unified_state=lambda match_id: {"match": match})
    monkeypatch.setattr(universal_engine, "get_universal_engine", lambda: engine)
    return get_current_match("custom_test")["pitch_report"]


def test_missing_venue_evidence_is_not_filled_with_t20_defaults(monkeypatch):
    report = _match(monkeypatch, {"name": "Test ground"})
    assert report == {
        "surface_state": None,
        "dew_expectation": None,
        "average_first_innings": None,
        "chasing_win_rate": None,
        "powerplay_overs": None,
        "total_overs": None,
    }


def test_supplied_venue_evidence_including_zero_is_preserved(monkeypatch):
    report = _match(monkeypatch, {
        "name": "Test ground", "pitch_nature": "Dry",
        "dew_factor": 0, "avg_first_innings": 245,
        "chasing_win_pct": 0, "powerplay_overs": 10,
        "total_overs": 50,
    })
    assert report == {
        "surface_state": "Dry", "dew_expectation": "Dew factor: 0",
        "average_first_innings": 245, "chasing_win_rate": 0,
        "powerplay_overs": 10, "total_overs": 50,
    }
