"""Regression tests for historical H2H records and prior-only pairs."""
import pytest

from gl_engine.matchup_engine import MatchupRecord, MatchupEngine, MatchupShrinkageEngine


def record(balls=10, runs=13, dots=4):
    return MatchupRecord("a", "Batter", "b", "Bowler", balls, runs, 0, dots,
                         2 if balls else 0, 0, "pace", "T20")


def test_observed_dot_fraction_and_shrinkage():
    result = MatchupShrinkageEngine(prior_strength=20).shrink_matchup(record())
    assert result.dot_balls == 4
    assert result.raw_dot_rate == pytest.approx(0.4)
    assert result.shrunk_dot_rate == pytest.approx(0.4333)
    zero = MatchupShrinkageEngine().shrink_matchup(record(0, 0, 0))
    assert zero.dot_balls == 0
    assert zero.raw_dot_rate == pytest.approx(0.45)
    assert zero.confidence_label == "PRIOR_ONLY"


def test_aggregation_preserves_dots_and_inverse_matchup():
    data = MatchupEngine().build_matchups(
        [{"id": "a", "name": "Batter"}],
        [{"id": "b", "name": "Bowler"}, {"id": "c", "name": "Other"}],
        [record(), record(20, 25, 8)],
    )
    pair = data["batter_matchups"]["a"]["b"]
    assert pair.balls_faced == 30
    assert pair.dot_balls == 12
    assert pair.raw_dot_rate == pytest.approx(0.4)
    assert data["bowler_matchups"]["b"]["a"] is pair
    assert data["batter_matchups"]["a"]["c"].confidence_label == "PRIOR_ONLY"
    assert 0 <= data["encounter_probabilities"]["a"]["b"].encounter_probability <= 1
