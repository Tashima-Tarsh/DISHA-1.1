import json
from datetime import date

from gl_engine.intelligence.universal_registry import partition_for, quality_status, CompetitionKey, format_rules


def test_chronological_partitions_do_not_overlap():
    assert partition_for(date(2024, 12, 31), train_end=date(2025, 1, 1), calibration_end=date(2026, 1, 1)) == "train"
    assert partition_for(date(2025, 1, 1), train_end=date(2025, 1, 1), calibration_end=date(2026, 1, 1)) == "calibration"
    assert partition_for(date(2026, 1, 1), train_end=date(2025, 1, 1), calibration_end=date(2026, 1, 1)) == "test"


def test_format_specific_rules():
    assert format_rules({"match_type": "T20", "event": {"name": "The Hundred"}})["legal_balls_per_innings"] == 100
    assert format_rules({"match_type": "ODI"})["legal_balls_per_innings"] == 300
    assert format_rules({"match_type": "Test"})["legal_balls_per_innings"] is None


def test_competition_and_quality_status():
    key = CompetitionKey("T20", "Big Bash League", "male")
    row = ("bbl", key, {"matches": 100, "deliveries": 1000, "players": {"a"}, "dates": ["2024-01-01"],
                        "missing_registry": 0, "missing_venue": 0, "missing_toss": 0, "duplicate_match_ids": 0})
    assert quality_status(row) == "ELIGIBLE_FOR_INDEPENDENT_VALIDATION"
    small = ("ilt", key, {**row[2], "matches": 3})
    assert quality_status(small) == "INSUFFICIENT_EVIDENCE"
