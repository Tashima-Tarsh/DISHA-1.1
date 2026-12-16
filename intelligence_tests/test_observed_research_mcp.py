import asyncio
import json
from pathlib import Path
import zipfile

import pytest

from gl_engine import observed_research_mcp
from gl_engine.observed_analytics import similar_chases


def test_local_archive_requires_explicit_existing_zip(monkeypatch):
    monkeypatch.delenv("DISHA_OBSERVED_ARCHIVE", raising=False)
    observed_research_mcp._ARCHIVE = observed_research_mcp._DOCUMENTS = None
    with pytest.raises(RuntimeError, match="DISHA_OBSERVED_ARCHIVE"):
        observed_research_mcp._documents()


def test_observed_mcp_exposes_only_two_bounded_historical_tools(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    archive = tmp_path / "history.zip"
    source = Path("data/cricsheet/ipl_json.zip")
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(archive, "w") as target:
        target.writestr("1082591.json", original.read("1082591.json"))
    monkeypatch.setenv("DISHA_OBSERVED_ARCHIVE", str(archive))
    observed_research_mcp._ARCHIVE = observed_research_mcp._DOCUMENTS = None
    server = observed_research_mcp.create_server()
    tools = asyncio.run(server.list_tools())
    assert {tool.name for tool in tools} == {"cricket_observed_players", "cricket_similar_chases"}
    documents = observed_research_mcp._documents()
    assert list(documents) == ["1082591"]
    day = documents["1082591"]["info"]["dates"][0]
    with pytest.raises(Exception, match="cutoff|isoformat"):
        asyncio.run(server.call_tool("cricket_observed_players", {"before": "invalid", "gender": "male", "format": "T20"}))
    result = asyncio.run(server.call_tool("cricket_observed_players", {"before": day, "gender": "male", "format": "T20"}))
    content = json.loads(result[0].text)
    assert content["matches"] == 0 and content["players"] == {}
    assert content["status"] == "OBSERVED_HISTORICAL_RESEARCH"
    observed_research_mcp._ARCHIVE = observed_research_mcp._DOCUMENTS = None


def test_similar_chase_input_cutoff_and_tolerances_cannot_leak_future():
    rows = [{"match_id": "old", "date": "2024-01-01", "evidence_ref": "old:1", "runs_needed": 10,
             "balls_remaining": 6, "wickets_in_hand": 5, "won": True},
            {"match_id": "same-day", "date": "2024-01-02", "evidence_ref": "same:1", "runs_needed": 10,
             "balls_remaining": 6, "wickets_in_hand": 5, "won": False}]
    result = similar_chases(rows, runs_needed=10, balls_remaining=6, wickets_in_hand=5,
                            runs_tolerance=0, balls_tolerance=0, wickets_tolerance=0, before="2024-01-02")
    assert result["observations"] == 1 and result["states"][0]["match_id"] == "old"
    with pytest.raises(ValueError):
        similar_chases(rows, runs_needed=10, balls_remaining=6, wickets_in_hand=5, runs_tolerance=-1)
    with pytest.raises(ValueError):
        similar_chases([{}], runs_needed=10, balls_remaining=6, wickets_in_hand=5)
