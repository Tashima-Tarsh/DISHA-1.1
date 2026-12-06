"""Regression coverage for PR30 cleanup; no live credentials or fake live evidence."""
from gl_engine.player_battles_mcp import PlayerBattlesMCPEngine
from gl_engine.daily_match_sync import DailyMatchSyncEngine
from gl_engine.official_scoring import RULE_VERSION, score_official
from edgeforge.score.dream11 import Dream11Scorer
from edge.score import BatLine, BowlLine, FieldLine, points


def test_legacy_matchup_never_substitutes_fixed_dossier():
    engine = PlayerBattlesMCPEngine()
    assert engine.matchups == []
    assert engine.query_h2h_battle("Abhishek Sharma", "Roston Chase") is None
    assert engine.get_venue_player_telemetry("Dubai") == []


def test_supplied_matchup_requires_exact_pair_and_observed_counts():
    row = dict(batter="A Smith", bowler="B Jones", balls=10, runs=8,
               dismissals=1, dots=3, fours=1, sixes=0)
    engine = PlayerBattlesMCPEngine([row])
    assert engine.query_h2h_battle("Smith", "Jones") is None
    assert engine.query_h2h_battle("A Smith", "B Jones").dot_balls == 3
    incomplete = dict(row)
    incomplete.pop("dots")
    assert PlayerBattlesMCPEngine([incomplete]).query_h2h_battle("A Smith", "B Jones") is None


def test_scorecard_fails_closed_without_explicit_crosswalk():
    result = DailyMatchSyncEngine().fetch_live_commentary_and_scorecard("fixture")
    assert result["status"] == "UNAVAILABLE"
    assert result["scorecard"] is None


def test_explicit_versioned_score_adapter_parity():
    expected = score_official(match_format="T20", runs=40, balls_faced=30, fours=4,
                              sixes=2, wickets=1, overs_bowled=2.4, runs_conceded=12)
    legacy = points(BatLine(runs=40, balls=30, fours=4, sixes=2),
                    BowlLine(balls=16, runs=12, wickets=1), FieldLine(), True,
                    rule_version=RULE_VERSION)
    edgeforge = Dream11Scorer().calculate(runs=40, balls_faced=30, fours=4, sixes=2,
                     wickets=1, overs_bowled=2.4, runs_conceded=12, rule_version=RULE_VERSION)
    assert legacy == edgeforge.total == expected["total_points"]


def test_explicit_live_sources_are_unreconciled_and_reject_wrong_id(monkeypatch):
    from gl_engine.providers.sportmonks_api import SportmonksCricketClient
    from gl_engine.cricketdata_api import CricketDataClient
    monkeypatch.setenv("SPORTMONKS_API_TOKEN", "test-only")
    monkeypatch.setenv("CRICKETDATA_API_KEY", "test-only")
    monkeypatch.setattr(SportmonksCricketClient, "get_fixture_details",
                        lambda *args, **kw: {"id": 12, "batting": [{"runs": 20}], "unrelated": "not exposed"})
    monkeypatch.setattr(CricketDataClient, "get_match_scorecard",
                        lambda *args, **kw: {"id": "cd-12", "scorecard": [{"batting": []}]})
    engine = DailyMatchSyncEngine()
    observed = engine.fetch_live_commentary_and_scorecard("canonical", sportmonks_fixture_id="12", cricketdata_match_id="cd-12")
    assert observed["status"] == "PROVIDER_RESPONSES_UNRECONCILED"
    assert observed["independent_scorecard_verified"] is False
    assert observed["scorecard"] is None
    assert "unrelated" not in observed["provider_responses"]["sportmonks"]
    assert engine.fetch_live_commentary_and_scorecard("canonical", sportmonks_fixture_id="13", cricketdata_match_id="cd-12")["status"] == "UNAVAILABLE"


def test_canonical_evidence_bridge_and_live_provider_costs_require_authorization(monkeypatch):
    from fastapi.testclient import TestClient
    from gl_engine.web_app import app
    from gl_engine import aws_research_mcp
    monkeypatch.setenv("CRICKET_ADMIN_TOKEN", "test-only")
    monkeypatch.setattr(aws_research_mcp, "fetch", lambda route, **kwargs: {"route": route, **kwargs, "rows": []})
    path = "/api/v1/evidence/matchup?batter=a&bowler=b&before=2026-12-06&gender=male&format=T20"
    with TestClient(app) as client:
        assert client.get(path).status_code == 401
        assert client.get("/api/sync/match-commentary/m?sportmonks_fixture_id=12&cricketdata_match_id=cd-12").status_code == 401
        result = client.get(path, headers={"Authorization": "Bearer test-only"})
        assert result.status_code == 200
        assert result.json()["route"] == "matchup-dated"


def test_current_evidence_scoring_api_rejects_incomplete_inputs():
    from fastapi.testclient import TestClient
    from gl_engine.web_app import app
    from gl_engine.evidence_scoring import RULE_VERSION as CURRENT_VERSION, FIELDS
    payload = {"rule_version": CURRENT_VERSION, "match_format": "T20", "role": "BAT",
               "appearance": "STARTING_XI", "stats": dict.fromkeys(FIELDS, 0),
               "dismissed": True, "evidence_source": "unit-test-only"}
    with TestClient(app) as client:
        response = client.post("/api/v1/score/evidence", json=payload)
        assert response.status_code == 200
        assert response.json()["base_points"] == 2
        assert response.json()["historical_contest_reconciled"] is False
        payload["stats"].pop("catches")
        assert client.post("/api/v1/score/evidence", json=payload).status_code == 422
