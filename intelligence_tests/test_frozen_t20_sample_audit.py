import json
from pathlib import Path

import pytest

from scripts.audit_frozen_t20_samples import evaluate, read_rows, validate_rows


def row(match_id, day, split):
    return {
        "match_id": match_id,
        "date": day,
        "league": "test",
        "split": split,
        "audited": 40,
        "player_ids": [f"p{i}" for i in range(22)],
        "roles": ["BAT"] * 22,
        "team_totals": [[100, 120]] * 40,
        "wickets": [[5, 6]] * 40,
        "players": [[10] * 22] * 40,
        "actual_team_totals": [100, 120],
        "actual_wickets": [5, 6],
        "actual_players": [10] * 22,
        "winner": 0,
    }


def fixture_rows():
    return [
        row("f1", "2025-01-01", "fit"),
        row("f2", "2025-02-01", "fit"),
        row("c1", "2025-07-01", "calibration"),
        row("c2", "2025-08-01", "calibration"),
        row("t1", "2026-01-01", "test"),
        row("t2", "2026-02-01", "test"),
    ]


def source():
    metric_keys = ("raw_mae", "cal_mae", "raw_coverage", "cal_coverage", "raw_bias",
                   "cal_bias", "raw_interval_score", "cal_interval_score")
    empty = {"metrics": dict.fromkeys(metric_keys, 0)}
    return {
        "inventory": {"simulated_matches": 6, "trajectories": 240},
        "match_counts": {"fit": 2, "calibration": 2, "test": 2},
        "team_totals": {"parameters": {"bias_by_innings": [0, 0], "interval_expansion": 0}, "test": empty},
        "wickets": {"parameters": {"bias_by_innings": [0, 0], "interval_expansion": 0}, "test": empty},
        "players": {"parameters": {"bias_by_role": {}, "pooled_bias": 0,
                                    "interval_expansion_by_role": {}, "pooled_expansion": 0},
                    "test": empty},
    }


def test_validate_rows_accepts_complete_chronological_evidence():
    result = validate_rows(fixture_rows(), source(), "male")
    assert result["matches"] == 6
    assert result["trajectories"] == 240
    assert result["chronology_verified"] is True
    assert result["date_ranges"]["test"] == ["2026-01-01", "2026-02-01"]


def test_read_rows_authenticates_sha256(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text('{"match_id":"x"}\n')
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        read_rows(path, expected_sha256="0" * 64)


def test_duplicate_match_ids_fail(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text('{"match_id":"x"}\n{"match_id":"x"}\n')
    with pytest.raises(ValueError, match="Duplicate match IDs"):
        read_rows(path)


def test_chronology_and_trajectory_failures():
    rows = fixture_rows()
    rows[2]["date"] = "2024-12-31"
    with pytest.raises(ValueError, match="chronology overlap"):
        validate_rows(rows, source(), "male")
    rows = fixture_rows()
    rows[0]["audited"] = 39
    with pytest.raises(ValueError, match="Incomplete trajectories"):
        validate_rows(rows, source(), "male")


def test_evaluate_rejects_manifest_metric_discrepancy():
    rows = fixture_rows()
    manifest = source()
    with pytest.raises(ValueError, match="manifest/sample discrepancy"):
        evaluate(rows, manifest)
