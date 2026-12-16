import pytest

from scripts.diagnose_bbl_full_match import diagnostics, summarize_errors


def test_full_match_diagnostics_measure_bias_not_calibration():
    document = {"schema_version": "disha.bbl.full-match-validation.v1", "analyses": [{
        "team_totals": {"A": [100, 120], "B": [80, 100]},
        "actual_totals": {"A": 100, "B": 100},
        "wickets": {"A": [2, 4], "B": [3, 5]}, "actual_wickets": {"A": 2, "B": 4},
        "errors": [5.0, -5.0]}]}
    result = diagnostics(document)
    assert result["totals"]["A"]["mean_error"] == 10
    assert result["totals"]["B"]["mean_error"] == -10
    assert result["fantasy_bias"]["mae"] == 5
    assert result["official_fantasy_ground_truth"] is False


def test_empty_errors_fail_closed():
    with pytest.raises(ValueError):
        summarize_errors([])
