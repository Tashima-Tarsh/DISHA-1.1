import pytest

from gl_engine.player_outcome_uncertainty import beta_interval, observed_outcome_rates
from intelligence_tests.test_observed_analytics import scorecard


def test_jeffreys_interval_has_sample_size_and_valid_bounds():
    small = beta_interval(1, 2)
    large = beta_interval(50, 100)
    assert small["effective_sample"] == 2
    assert 0 <= small["interval"][0] <= small["mean"] <= small["interval"][1] <= 1
    assert large["interval"][1] - large["interval"][0] < small["interval"][1] - small["interval"][0]
    assert beta_interval(0, 0)["mean"] is None
    with pytest.raises(ValueError):
        beta_interval(3, 2)
    with pytest.raises(ValueError):
        beta_interval(1.5, 2)


def test_observed_outcomes_exclude_illegal_deliveries_and_non_boundaries():
    result = observed_outcome_rates({"m1": scorecard()}, before="2024-01-02")
    assert result["matches"] == 1 and result["deliveries"] == 9
    assert result["boundaries"] == 1
    assert result["batter_dismissals"] == 4
    assert result["bowler_credited_wickets"] == 2
    assert result["calibrated_forecast"] is False
