"""Simulation dimensions are validated before fixture lookup or NumPy allocation."""
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from gl_engine.routes.optimization import SimulationRequest, simulate_gl_teams_endpoint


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
            simulate_gl_teams_endpoint(SimulationRequest.model_validate(payload))
    resolve.assert_not_called()


def test_valid_small_simulation_request_remains_wired_to_engine():
    state = {"players": []}
    with patch("gl_engine.universal_engine.get_universal_engine") as resolve, \
         patch("gl_engine.unique_engine.unique_team_engine._simulate_rank1_distribution", return_value=[]) as engine_sim:
        resolve.return_value.get_unified_state.return_value = state
        result = simulate_gl_teams_endpoint(SimulationRequest.model_validate(
            {"match_id": "fixture", "n_sims": 24, "contest_size": 1000, "teams": [{"id": "legal"}]}))
    assert result["status"] == "success"
    assert result["n_simulations"] == 24
    engine_sim.assert_called_once()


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
