from gl_engine.intelligence.player_models import batting_estimate, bowling_estimate, matchup_estimate, shrink_rate


def test_shrinkage_preserves_order_and_zero_observation_fallback():
    assert shrink_rate(0, 0, 1.2, 80) == 1.2
    low = shrink_rate(6, 6, 1.2, 80)
    high = shrink_rate(60, 60, 1.2, 80)
    assert 1.0 < high < low < 1.2
    assert high > 1.0


def test_player_estimates_are_player_specific_and_uncertain():
    stats = {"deliveries": 100, "runs": 160}
    result = batting_estimate(stats, 1.2, 80)
    assert result["runs_per_delivery"] > 1.2
    assert result["effective_sample"] == 100
    empty = batting_estimate({"deliveries": 0, "runs": 0}, 1.2, 80)
    assert empty["status"] == "NO_OBSERVED_BATTING_EVIDENCE"
    assert bowling_estimate({"bowling_deliveries": 60, "conceded": 60}, 1.2, 80)["runs_per_delivery"] < 1.2
    assert matchup_estimate({"deliveries": 0}, 1.2)["effective_sample"] == 0
