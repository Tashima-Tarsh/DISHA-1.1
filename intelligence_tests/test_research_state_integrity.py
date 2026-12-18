import json
from pathlib import Path


def test_research_state_records_verified_universal_execution_once():
    state = json.loads(Path("docs/research/state.json").read_text())
    record = state["bbl"]["universal_matchday"]
    assert record["http_status"] == 200
    assert record["persistence_readback_verified"] is True
    assert record["record_id"] == "5c8c8d9a7a5d4b1ca9af73bec736de63"
    assert state["source_revision"] == "dbc679da19e70907a6deaa490fabfee63299047e"
    assert state["bbl"]["universal_matchday"]["lambda_version"] == 20
    assert state["bbl"]["universal_matchday"]["full_match_evaluation"]["ilt20_matches"] == 8
    assert state["controller"]["production_promotion"] is False
    assert state["controller"]["scientific_promotion"] is False
