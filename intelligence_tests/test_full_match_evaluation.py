import numpy as np
import pytest

from gl_engine.intelligence.full_match_evaluation import outcome_metrics, validate_trajectory, winner_probabilities


def trace(runs_a=160, wickets_a=8, runs_b=140, wickets_b=8, legal_a=120, legal_b=120):
    return [{"runs": runs_a, "wickets": wickets_a, "legal_balls": legal_a},
            {"runs": runs_b, "wickets": wickets_b, "legal_balls": legal_b}]


def test_trajectory_reconciliation_accepts_valid_early_chase():
    result = trace(runs_b=161, legal_b=100)
    assert validate_trajectory(result, [], [str(i) for i in range(22)]) is True


def test_incomplete_chase_is_rejected():
    with pytest.raises(ValueError, match="Incomplete"):
        validate_trajectory(trace(runs_b=130, legal_b=100), [], [str(i) for i in range(22)])


def test_invalid_boundary_chase_is_rejected():
    with pytest.raises(ValueError, match="overshot"):
        validate_trajectory(trace(runs_b=180), [], [str(i) for i in range(22)])


def test_winner_log_loss_brier_and_totals():
    result = outcome_metrics([
        {"team_totals": {"A": {"mean": 150}, "B": {"mean": 140}}, "winner_probabilities": {"A": .7, "B": .2, "TIE": .1}},
        {"team_totals": {"A": {"mean": 130}, "B": {"mean": 160}}, "winner_probabilities": {"A": .3, "B": .6, "TIE": .1}},
    ], [{"match_id": "m1", "team_totals": {"A": 160, "B": 150}, "winner": "A"},
        {"match_id": "m2", "team_totals": {"A": 140, "B": 160}, "winner": "B"}])
    assert result["matches"] == 2
    assert result["team_total_mae"] == 7.5
    assert result["winner_brier"] == pytest.approx(.2)
    assert result["winner_log_loss"] > 0
    assert len(result["paired_mse_ci95"]) == 2


def test_odi_full_innings_and_early_chase_accounting():
    ids=[str(i) for i in range(22)]
    good=trace(runs_a=250,runs_b=251,legal_a=300,legal_b=270)
    assert validate_trajectory(good,[],ids,match_format="ODI")
    with pytest.raises(ValueError,match="Incomplete first"):
        validate_trajectory(trace(legal_a=120,legal_b=300),[],ids,match_format="ODI")
    with pytest.raises(ValueError,match="Illegal innings"):
        validate_trajectory(good,[],ids,match_format="T20")
    with pytest.raises(ValueError,match="22 unique"):
        validate_trajectory(good,[],ids+[ids[0]],match_format="ODI")
