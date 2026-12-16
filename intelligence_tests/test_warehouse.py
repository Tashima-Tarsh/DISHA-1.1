import json
from datetime import date

import pytest

from gl_engine.intelligence.warehouse import CricketEvidenceWarehouse


def document(mid, day, batter="a", runs=4):
    return {"info": {"dates": [day], "gender": "female", "match_type": "T20", "teams": ["A", "B"],
                     "players": {"A": [batter], "B": ["b"]}, "registry": {"people": {batter: batter, "b": "b"}}},
            "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{"batter": batter, "bowler": "b", "runs": {"batter": runs, "extras": 0, "total": runs}}]}]}]}


def test_cross_archive_identity_and_cutoff():
    warehouse = CricketEvidenceWarehouse()
    warehouse.ingest("a", [("m1", document("m1", "2024-01-01"))])
    warehouse.ingest("b", [("m2", document("m2", "2024-02-01", runs=6))])
    result = warehouse.retrieve(cutoff=date(2024, 3, 1), match_id="m2", gender="female", match_format="T20")
    assert result["players"]["a"]["batting"]["deliveries"] == 1
    assert result["counts"]["eligible_matches"] == 1
    assert result["matchups"]["a|b"]["runs"] == 4


def test_future_match_cannot_change_evidence():
    warehouse = CricketEvidenceWarehouse()
    warehouse.ingest("a", [("m1", document("m1", "2024-01-01"))])
    before = warehouse.retrieve(cutoff=date(2024, 1, 2), gender="female", match_format="T20")
    warehouse.ingest("future", [("m2", document("m2", "2025-01-01", runs=6))])
    after = warehouse.retrieve(cutoff=date(2024, 1, 2), gender="female", match_format="T20")
    assert before["players"]["a"]["batting"]["runs"] == after["players"]["a"]["batting"]["runs"] == 4


def test_wides_and_noballs_have_separate_balls_faced_and_legal_deliveries():
    extras_document = {"info": {"dates": ["2024-01-01"], "gender": "male", "match_type": "T20",
                          "teams": ["A", "B"], "players": {"A": ["a"], "B": ["b"]},
                          "registry": {"people": {"a": "a", "b": "b"}}},
                "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [
                    {"batter": "a", "bowler": "b", "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"wides": 1}},
                    {"batter": "a", "bowler": "b", "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"noballs": 1}},
                    {"batter": "a", "bowler": "b", "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"byes": 1}},
                    {"batter": "a", "bowler": "b", "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"legbyes": 1}},
                ]}]}]}
    warehouse = CricketEvidenceWarehouse()
    warehouse.ingest("source", [("m", extras_document)])
    result = warehouse.retrieve(cutoff=date(2024, 1, 2))
    batting = result["players"]["a"]["batting"]
    bowling = result["players"]["b"]["bowling"]
    assert batting["deliveries"] == 4 and batting["balls_faced"] == 3
    assert bowling["deliveries"] == 4 and bowling["legal_balls"] == 2
    assert bowling["conceded"] == 2
    assert result["matchups"]["a|b"]["legal_balls"] == 2

    warehouse = CricketEvidenceWarehouse()
    warehouse.ingest("a", [("m1", document("m1", "2024-01-01"))])
    with pytest.raises(ValueError, match="Duplicate source ingestion"):
        warehouse.ingest("a", [("m2", document("m2", "2024-02-01"))])
