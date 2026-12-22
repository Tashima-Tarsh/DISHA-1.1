import copy

import numpy as np
import pytest

from gl_engine.intelligence.contest_rank import calibration, estimate_rank, lineup_weights


def fixture():
    ids = [f"p{i}" for i in range(22)]
    x = np.tile(np.arange(22, dtype=float), (24, 1))
    entries = [
        {"entry_id": "mine", "player_ids": ids[:11], "captain_id": "p0", "vice_captain_id": "p1", "mine": True},
        {"entry_id": "opponent", "player_ids": ids[11:], "captain_id": "p11", "vice_captain_id": "p12", "mine": False},
    ]
    for entry in entries:
        entry["observed_at"] = "2026-12-18T09:00:00Z"
    return x, ids, entries


def test_exact_empirical_sole_and_tied_rank_probabilities():
    x, ids, entries = fixture()
    result = estimate_rank(x, ids, entries, forecast_cutoff="2026-12-18T10:00:00Z",
                           field_observed_at="2026-12-18T09:00:00Z", source="timestamped contest export")
    # Base sums: ours 55 + captain 0 + vice 0.5 = 55.5; opponents 176 + 11 + 6 = 193.
    assert result["sole_rank_one_probability"] == 0
    assert result["tied_first_probability"] == 0
    entries[1]["player_ids"] = entries[0]["player_ids"]
    entries[1]["captain_id"], entries[1]["vice_captain_id"] = "p0", "p1"
    result = estimate_rank(x, ids, entries, forecast_cutoff="2026-12-18T10:00:00Z",
                           field_observed_at="2026-12-18T09:00:00Z", source="timestamped contest export")
    assert result["probabilities"]["sole_first"] == {"count": 0, "probability": 0, "mcse": 0}
    assert result["tied_first_probability"] == 1
    assert result["top_including_ties_probability"] == 1
    assert result["probabilities"]["tied_at_first"]["count"] == 24
    assert result["expected_rank"] == 1
    assert result["top_5_probability"] == 1
    assert result["probabilities"]["top_5"]["count"] == 24
    assert not result["guaranteed_rank_one"]
    assert result["calibration_status"].startswith("UNCALIBRATED")


def test_joint_rows_are_match_realizations_and_all_opponents_are_used():
    x, ids, entries = fixture()
    x = np.vstack([x, np.zeros(22), np.zeros(22)])
    for j in range(2):
        entries.append({"entry_id": f"other{j}", "player_ids": ids[:11],
                        "captain_id": "p0", "vice_captain_id": "p1", "mine": False, "observed_at": "2026-12-18T09:00:00Z"})
    result = estimate_rank(x, ids, entries, forecast_cutoff="2026-12-18T10:00:00Z",
                           field_observed_at="2026-12-18T09:00:00Z", source="contest export")
    assert result["probabilities"]["tied_at_first"]["count"] == 2
    assert result["probabilities"]["sole_first"]["count"] == 0
    assert result["opponent_entries"] == 3


def test_missing_timestamp_or_incomplete_evidence_fails_closed():
    x, ids, entries = fixture()
    with pytest.raises(ValueError, match="precede"):
        estimate_rank(x, ids, entries, forecast_cutoff="2026-12-18T10:00:00Z",
                      field_observed_at="2026-12-18T10:00:01Z", source="contest export")
    with pytest.raises(ValueError, match="one opponent"):
        estimate_rank(x, ids, [entries[0]], forecast_cutoff="2026-12-18T10:00:00Z",
                      field_observed_at="2026-12-18T09:00:00Z", source="contest export")
    with pytest.raises(ValueError, match="Distinct"):
        lineup_weights(ids[:11], "p0", "p0", ids, {"source": "rules", "captain_multiplier": 2, "vice_multiplier": 1.5})
    bad = copy.deepcopy(entries)
    bad[1]["mine"] = None
    with pytest.raises(ValueError, match="marker"):
        estimate_rank(x, ids, bad, forecast_cutoff="2026-12-18T10:00:00Z",
                      field_observed_at="2026-12-18T09:00:00Z", source="contest export")


def test_calibration_uses_complete_observed_outcomes_and_chronology():
    row = {"forecast_id": "forecast", "forecast_sha256": "a" * 64, "forecast_cutoff": "2026-12-18T10:00:00Z",
           "field_observed_at": "2026-12-18T09:00:00Z", "result_observed_at": "2026-12-18T20:00:00Z",
           "predicted_sole_probability": .5, "predicted_tied_probability": .5,
           "actual_score": 100, "opponent_actual_scores": [101, 90], "result_source": "official contest export"}
    result = calibration([row])
    assert result["contests"] == 1
    assert result["observed_sole_rank_one_rate"] == 0
    assert result["observed_tied_first_rate"] == 0
    assert result["sole_rank_one_brier"] == .25
    assert not result["qualified"]
    tied = calibration([{**row, "opponent_actual_scores": [100, 90]}])
    assert tied["observed_tied_first_rate"] == 1
    assert tied["observed_sole_rank_one_rate"] == 0
    with pytest.raises(ValueError, match="follow"):
        calibration([{**row, "result_observed_at": row["forecast_cutoff"]}])
    with pytest.raises(ValueError, match="Complete opponent"):
        calibration([{**row, "opponent_actual_scores": []}])


def test_field_snapshot_chronology_and_structural_lineup_validation():
    x,ids,entries=fixture()
    entries[1]["observed_at"]="2026-12-18T09:01:00Z"
    with pytest.raises(ValueError,match="field snapshot"):
        estimate_rank(x,ids,entries,forecast_cutoff="2026-12-18T10:00:00Z",
                      field_observed_at="2026-12-18T09:00:00Z",source="test")
    with pytest.raises(ValueError,match="eleven"):
        lineup_weights("abcdefghijk","a","b",list("abcdefghijklmnopqrstuv"),
                       {"source":"test","captain_multiplier":2,"vice_multiplier":1.5})
