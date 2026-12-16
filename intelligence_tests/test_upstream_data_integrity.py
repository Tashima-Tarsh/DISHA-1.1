"""Upstream-informed data integrity regressions; no service credentials."""
from copy import deepcopy
from datetime import date
import json

import pytest

from gl_engine.cricsheet_ingestion import CricsheetMatchParser, CricsheetIngestor
from gl_engine.intelligence.universal_registry import (
    archive_structure_errors, audit_archive, format_rules, partition_for, quality_status, serialize,
)


def document(competition="BBL", gender="male"):
    return {"info": {
        "teams": ["A", "B"], "players": {"A": ["a"], "B": ["b", "c"]},
        "event": {"name": competition}, "match_type": "T20", "gender": gender,
        "dates": ["2026-01-01"], "venue": "Ground", "toss": {"winner": "A", "decision": "bat"},
        "overs": 20, "balls_per_over": 6, "registry": {"people": {"a": "id-a", "b": "id-b", "c": "id-c"}},
        "outcome": {"winner": "B", "by": {"wickets": 2}}, "player_of_match": ["b"],
    }, "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{
        "batter": "a", "bowler": "b", "non_striker": "a",
        "runs": {"batter": 0, "extras": 0, "total": 0},
        "wickets": [{"kind": "caught", "player_out": "a", "fielders": [{"name": "c"}]}],
    }]}]}]}


def test_cricsheet_parser_preserves_ids_and_modern_schema():
    doc = document()
    first = CricsheetMatchParser(doc, "1234.json").parse()
    second = CricsheetMatchParser(doc, "1234.json").parse()
    assert first["match"]["match_id"] == "1234"
    assert first["match"]["format"] == 20
    assert first["match"]["balls_per_over"] == 6
    assert first["match"]["win_by_wickets"] == 2
    assert first["match"]["player_of_match"] == ["b"]
    assert {p["cricsheet_id"] for p in first["players"]} == {"id-a", "id-b", "id-c"}
    ball = first["deliveries"][0]
    assert ball["match_id"] == first["toss"]["match_id"] == first["squads"][0]["match_id"] == "1234"
    assert ball["is_wicket"] and ball["wicket_kind"] == "caught"
    assert ball["wicket_player_out"] == "a" and ball["wicket_fielder"] == "c"
    assert ball["delivery_id"] == second["deliveries"][0]["delivery_id"]
    assert CricsheetMatchParser(doc, "other.json").parse()["deliveries"][0]["delivery_id"] != ball["delivery_id"]


def test_ingestion_counts_only_success_and_allows_retry(tmp_path, monkeypatch):
    class Warehouse:
        def put_raw(self, *args, **kwargs):
            return None

    path = tmp_path / "1234.json"
    path.write_text(json.dumps(document()))
    (tmp_path / "bad.json").write_text("invalid")
    ingestor = CricsheetIngestor(Warehouse())

    def failed(*args):
        raise RuntimeError("storage failed")

    monkeypatch.setattr(ingestor, "_store_normalized", failed)
    report = ingestor.ingest_source(str(tmp_path))
    assert report.ingested == 0 and report.errors == 1 and report.skipped == 1
    monkeypatch.setattr(ingestor, "_store_normalized", lambda *args: None)
    assert ingestor._ingest_file(path, "test", {}) is True
    assert ingestor._ingest_file(path, "test", {}) is False


def test_audit_filters_groups_and_deduplicates():
    a, b, c = document(), document("IPL"), document("WBBL", "female")
    rows = audit_archive([("mixed", [("1", a), ("1", a), ("2", b), ("3", c)])])
    serialized = {row[1].competition: serialize(row) for row in rows}
    assert set(serialized) == {"BBL", "IPL"}
    assert serialized["BBL"]["matches"] == serialized["IPL"]["matches"] == 1
    assert serialized["BBL"]["duplicate_match_ids"] == 1
    assert serialized["BBL"]["deliveries"] == 1
    assert serialized["BBL"]["status"] == "INVALID_OR_DUPLICATE_ARCHIVE_RECORDS"
    assert audit_archive([("mixed", [("1", a)])], gender="female") == []


def test_invalid_run_accounting_is_reported_not_qualified():
    doc = deepcopy(document())
    doc["innings"][0]["overs"][0]["deliveries"][0]["runs"]["total"] = 4
    assert archive_structure_errors(doc) == ["run_total_mismatch"]
    row = audit_archive([("bad", [("1", doc)])])[0]
    assert serialize(row)["invalid_structure"] == 1
    assert quality_status(row, minimum_matches=1) == "INVALID_OR_DUPLICATE_ARCHIVE_RECORDS"


def test_unknown_formats_and_reversed_cutoffs_fail_explicitly():
    with pytest.raises(ValueError, match="Unsupported"):
        format_rules({"match_type": "unknown"})
    assert format_rules({"match_type": "IT20"})["legal_balls_per_innings"] == 120
    with pytest.raises(ValueError, match="cutoff"):
        partition_for(date(2026, 1, 1), train_end=date(2026, 2, 1), calibration_end=date(2026, 1, 1))
