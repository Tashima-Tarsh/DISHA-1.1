import pytest

from gl_engine.intelligence.upstream_scientific_validation import (
    paired_match_comparison, winner_reliability,
)


def _pred(match_id, a, b, pa=.6, pb=.3, pt=.1):
    return {"match_id": match_id, "team_totals": {
        "A": {"mean": a}, "B": {"mean": b}},
        "winner_probabilities": {"A": pa, "B": pb, "TIE": pt}}


def _actual(match_id, a, b, winner):
    return {"match_id": match_id, "team_totals": {"A": a, "B": b},
            "winner": winner}


def test_paired_improvement_on_identical_matches():
    actual = [_actual("m1", 160, 150, "A"), _actual("m2", 140, 155, "B")]
    old = [_pred("m2", 100, 115, .8, .1, .1),
           _pred("m1", 120, 110, .2, .7, .1)]
    new = [_pred("m1", 160, 150, .8, .1, .1),
           _pred("m2", 140, 155, .1, .8, .1)]
    report = paired_match_comparison(old, new, actual, bootstrap=200, seed=9)
    assert report["matches"] == 2
    assert report["match_ids"] == ["m1", "m2"]
    for key in ("team_total_mae", "team_total_mse",
                "winner_log_loss", "winner_brier"):
        item = report["candidate_minus_incumbent"][key]
        assert item["delta"] < 0
        assert item["paired_delta_ci95"][1] < 0
    assert report["status"] == "RESEARCH_ONLY_NOT_CERTIFIED"


def test_unmatched_or_duplicate_matches_rejected():
    actual = [_actual("m1", 160, 150, "A")]
    candidate = [_pred("m2", 160, 150)]
    with pytest.raises(ValueError, match="identical match IDs"):
        paired_match_comparison([_pred("m1", 160, 150)], candidate, actual)
    with pytest.raises(ValueError, match="Duplicate"):
        paired_match_comparison([_pred("m1", 160, 150)] * 2,
                                [_pred("m1", 160, 150)], actual)


def test_invalid_probabilities_rejected_not_normalized():
    actual = [_actual("m1", 160, 150, "A")]
    broken = [_pred("m1", 160, 150, .6, .6, .1)]
    with pytest.raises(ValueError, match="sum to one"):
        paired_match_comparison(broken, broken, actual)


def test_winner_reliability_includes_tie_and_boundary_one():
    predictions = [_pred("m2", 150, 150, 0, 0, 1),
                   _pred("m1", 160, 100, 1, 0, 0)]
    actual = [_actual("m1", 160, 100, "A"),
              _actual("m2", 150, 150, "TIE")]
    report = winner_reliability(predictions, actual, bins=5)
    assert report["matches"] == 2
    assert set(report["classes"]) == {"A", "B", "TIE"}
    assert report["classes"]["A"]["ece"] == pytest.approx(0)
    assert report["classes"]["TIE"]["ece"] == pytest.approx(0)
    assert sum(row["n"] for row in report["classes"]["TIE"]["bins"]) == 2
