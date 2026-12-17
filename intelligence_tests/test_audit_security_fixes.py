import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gl_engine.web_app import app


def test_saved_team_read_requires_admin_authentication(monkeypatch):
    from tests._patch_free import patch
    monkeypatch.delenv("DISHA_ADMIN_TOKEN", raising=False)
    with TestClient(app) as client:
        response = client.get("/api/teams/saved")
        assert response.status_code in (401, 403, 503)


def test_analyst_missing_database_is_not_reported_as_connected(monkeypatch, tmp_path):
    from gl_engine import web_app
    from gl_engine.routes import optimization
    from gl_engine.models import Player
    from tests._patch_free import patch
    players = [Player(id="p", name="Player", role="BAT", team="A", credits=8, batting_style="RHB", batting_order_projected=1, bowling_hand="RIGHT")]
    with patch.object(web_app, "resolve_match_players", return_value=({"venue": {"name": "Unknown"}}, players)):
        with patch.object(optimization, "resolve_t20_db_path", return_value=tmp_path / "missing.duckdb"):
            with TestClient(app) as client:
                response = client.get("/api/analyst/query", params={"q": "status", "match_id": "custom"})
    assert response.status_code == 200
    assert "Database evidence unavailable" in response.json()["reply"]
    assert "Connected Database" not in response.json()["reply"]


def test_head_to_head_missing_database_fails_closed(monkeypatch, tmp_path):
    from gl_engine import web_app
    from gl_engine.routes import optimization
    from gl_engine.models import Player
    from tests._patch_free import patch
    players = [
        Player(id="a", name="Alpha Batter", role="BAT", team="A", credits=8, batting_style="RHB", batting_order_projected=1, bowling_hand="RIGHT"),
        Player(id="b", name="Beta Bowler", role="BOWL", team="B", credits=8, batting_style="RHB", batting_order_projected=1, bowling_hand="RIGHT"),
    ]
    with patch.object(web_app, "resolve_match_players", return_value=({"venue": {"name": "Unknown"}}, players)):
        with patch.object(optimization, "resolve_t20_db_path", return_value=tmp_path / "missing.duckdb"):
            with TestClient(app) as client:
                response = client.get("/api/analyst/query", params={"q": "Alpha Batter vs Beta Bowler", "match_id": "custom"})
    assert response.status_code == 503
    assert "unavailable" in response.text


def test_analyst_missing_venue_and_database_fields_are_explicit(monkeypatch, tmp_path):
    from gl_engine import web_app
    from gl_engine.models import Player
    from tests._patch_free import patch
    players = [Player(id="p", name="Player", role="BAT", team="A", credits=8, batting_style="RHB", batting_order_projected=1, bowling_hand="RIGHT")]
    with patch.object(web_app, "resolve_match_players", return_value=({"venue": {"name": "Unknown"}}, players)):
        with TestClient(app) as client:
            response = client.get("/api/analyst/query", params={"q": "venue soil dew pitch", "match_id": "custom"})
    assert response.status_code == 200
    body = response.json()
    assert "Unavailable observed venue fields" in body["reply"]
    assert "Red clay" not in body["reply"]
    assert "188" not in body["reply"]
    assert "70.0" not in body["reply"]
