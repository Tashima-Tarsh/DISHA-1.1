"""Regression tests for fail-closed fixture and legacy player boundaries."""
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from gl_engine.pipeline import GrandLeaguePipeline
from gl_engine.wt20_registry import WT20PlayerRegistry
from gl_engine.web_app import app

ROOT = Path(__file__).resolve().parents[1]

def test_no_shipped_fixture_outputs():
    for name in ("ind_wi_match.json", "today_ind_zim_lineups.json", "ten_scenarios.json", "mc_simulation_results.json"):
        assert not (ROOT / "gl_engine" / "data" / name).exists()
    assert not (ROOT / "data" / "saved_gl_entries.json").exists()
    assert not (ROOT / "data" / "processed" / "trigger_states.json").exists()

def test_legacy_pipeline_requires_explicit_fixture():
    with pytest.raises(ValueError, match="Explicit fixture"):
        GrandLeaguePipeline()

def test_unknown_player_never_becomes_another_player():
    registry = WT20PlayerRegistry()
    assert registry.get_all_players() == []
    with pytest.raises(KeyError):
        registry.get_player_id_or_default("unknown")

def test_fixed_fixture_endpoints_retired():
    with TestClient(app) as client:
        for route in ("/api/matchups", "/api/matchups/unknown/unknown", "/api/players/unknown/history", "/api/ortools/ten-scenarios"):
            assert client.get(route).status_code == 410
