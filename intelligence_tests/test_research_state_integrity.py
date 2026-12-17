import json
from pathlib import Path


def test_research_state_records_verified_universal_execution_once():
    state = json.loads(Path("research_state.json").read_text())
    record = state["bbl"]["universal_matchday"]
    assert record["http_status"] == 200
    assert record["persistence_readback_verified"] is True
    assert record["record_id"] == "5c8c8d9a7a5d4b1ca9af73bec736de63"
    assert state["source_revision"] == "2eab4006fac8aec4fe34d031e54a027959c0b657"
    assert state["controller"]["production_promotion"] is False
    assert state["controller"]["scientific_promotion"] is False
