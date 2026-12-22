"""Simulation dimensions and legal GL teams are checked before allocation."""
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from gl_engine.routes.optimization import simulate_gl_teams_endpoint


def roster():
    result = []
    for side in ("ALPHA", "BRAVO"):
        for i in range(11):
            role = "WK" if i == 0 else "BAT" if i < 3 else "AR" if i < 5 else "BOWL"
            result.append({"id": f"{side}_{i}", "name": f"{side} {i}", "team": side, "role": role,
                           "credits": 8.5, "predicted_points": 35 + i, "predicted_ownership": 20 + i})
    return result


def team(players):
    def pick(side, role, count):
        return [p for p in players if p["team"] == side and p["role"] == role][:count]
    selected = (pick("ALPHA", "WK", 1) + pick("ALPHA", "BAT", 2)
                + pick("ALPHA", "AR", 2) + pick("ALPHA", "BOWL", 2)
                + pick("BRAVO", "BAT", 1) + pick("BRAVO", "BOWL", 3))
    assert len(selected) == 11
    counts = {role: sum(p["role"] == role for p in selected) for role in ("WK", "BAT", "AR", "BOWL")}
    assert counts == {"WK": 1, "BAT": 3, "AR": 2, "BOWL": 5}
    assert sum(p["team"] == "ALPHA" for p in selected) == 7
    assert sum(p["team"] == "BRAVO" for p in selected) == 4
    return {"players": selected, "captain": selected[0], "vice_captain": selected[1]}


@pytest.mark.parametrize("payload", [
    {"match_id": "fixture", "n_sims": 0},
    {"match_id": "fixture", "n_sims": -1},
    {"match_id": "fixture", "n_sims": True},
    {"match_id": "fixture", "n_sims": 1.5},
    {"match_id": "fixture", "n_sims": "1.5"},
    {"match_id": "fixture", "n_sims": "not-a-number"},
    {"match_id": "fixture", "n_sims": 5001},
    {"match_id": "fixture", "contest_size": 0},
    {"match_id": "fixture", "contest_size": -10},
    {"match_id": "fixture", "contest_size": True},
    {"match_id": "fixture", "contest_size": 100001},
    {"match_id": "fixture", "n_sims": 5000, "contest_size": 100000, "teams": [{"id": "legal"}]},
    {"match_id": "fixture", "teams": [{} for _ in range(21)]},
    {"match_id": "fixture", "teams": []},
    {"match_id": "   "},
])
def test_invalid_simulation_request_fails_before_fixture_resolution(payload):
    if payload.get("n_sims") == 5000 and payload.get("contest_size") == 100000:
        assert payload["n_sims"] * min(payload["contest_size"], 1500) == 7_500_000
    with patch("gl_engine.universal_engine.get_universal_engine") as resolve:
        with pytest.raises((ValueError, HTTPException)):
            simulate_gl_teams_endpoint(payload)
    resolve.assert_not_called()


@pytest.mark.parametrize("invalid", ["malformed", "short", "duplicate", "same_cvc", "unknown", "credits", "roles", "sides"])
def test_illegal_gl_team_is_rejected_before_simulation(invalid):
    players = roster()
    selected = team(players)
    if invalid == "malformed": selected = {"id": "legal"}
    elif invalid == "short": selected["players"] = selected["players"][:10]
    elif invalid == "duplicate": selected["players"] = [players[0]] * 11
    elif invalid == "same_cvc": selected["vice_captain"] = selected["captain"]
    elif invalid == "unknown": selected["players"] = selected["players"][:10] + [{"id": "UNKNOWN"}]
    elif invalid == "credits": players[0]["credits"] = 30
    elif invalid == "roles": players[1]["role"] = players[2]["role"] = "BOWL"
    elif invalid == "sides":
        for player in selected["players"][:4]: player["team"] = "BRAVO"
        assert sum(p["team"] == "BRAVO" for p in selected["players"]) == 8
    with patch("gl_engine.universal_engine.get_universal_engine") as resolve, \
         patch("gl_engine.unique_engine.unique_team_engine._simulate_rank1_distribution") as engine_sim:
        resolve.return_value.get_unified_state.return_value = {"players": players}
        with pytest.raises(HTTPException) as error:
            simulate_gl_teams_endpoint({"match_id": "fixture", "n_sims": 24, "teams": [selected]})
    assert error.value.status_code == 422
    engine_sim.assert_not_called()


def test_unmocked_valid_gl_team_simulates_successfully():
    players = roster()
    selected = team(players)
    with patch("gl_engine.universal_engine.get_universal_engine") as resolve:
        resolve.return_value.get_unified_state.return_value = {"players": players}
        result = simulate_gl_teams_endpoint({"match_id": "fixture", "n_sims": 24, "contest_size": 1000, "teams": [selected]})
    assert result["status"] == "success"
    assert result["n_simulations"] == 24
    assert result["simulation_results"][0]["rank_1_probability_pct"] is None
    assert result["simulation_results"][0]["median_rank"] is None
    assert result["simulation_results"][0]["rank_metrics_status"] == "UNCALIBRATED_SCENARIO"


def test_fastapi_rejects_excess_work_before_fixture_lookup():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from gl_engine.routes.optimization import router

    app = FastAPI()
    app.include_router(router)
    with patch("gl_engine.universal_engine.get_universal_engine") as resolve:
        response = TestClient(app, raise_server_exceptions=False).post("/api/simulate", json={
            "match_id": "fixture", "n_sims": 5000, "contest_size": 100000, "teams": [{"id": "legal"}],
        })
    assert response.status_code == 422, response.text
    resolve.assert_not_called()


def test_fastapi_rejects_malformed_team_without_internal_error():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from gl_engine.routes.optimization import router

    app = FastAPI()
    app.include_router(router)
    with patch("gl_engine.universal_engine.get_universal_engine") as resolve:
        resolve.return_value.get_unified_state.return_value = {"players": roster()}
        response = TestClient(app, raise_server_exceptions=False).post("/api/simulate", json={
            "match_id": "fixture", "n_sims": 24, "teams": [{"id": "legal"}],
        })
    assert response.status_code == 422, response.text
