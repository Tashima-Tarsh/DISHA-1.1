import numpy as np

from gl_engine.intelligence.conditional_model import conditional_probabilities, match_probabilities


def test_conditional_model_is_normalized_and_player_specific():
    a = {"batting": {"deliveries": 100, "runs": 160, "dismissals": 5, "dots": 20, "fours": 20, "sixes": 5}}
    b = {"batting": {"deliveries": 100, "runs": 90, "dismissals": 15, "dots": 40, "fours": 10, "sixes": 2}}
    pa = conditional_probabilities(a, np.array([.35, .4, .03, .01, .1, .02, .05, .03, .01]))
    pb = conditional_probabilities(b, np.array([.35, .4, .03, .01, .1, .02, .05, .03, .01]))
    assert np.isclose(pa.sum(), 1) and np.isclose(pb.sum(), 1)
    assert not np.array_equal(pa, pb)
    assert pa[6] < pb[6]


def test_matchup_falls_back_to_player_prior_without_evidence():
    player = {"batting": {"deliveries": 50, "runs": 80, "dismissals": 4, "dots": 10, "fours": 8, "sixes": 2}, "matchups": {}}
    p = match_probabilities(player, "unknown", np.array([.35, .4, .03, .01, .1, .02, .05, .03, .01]))
    assert np.isclose(p.sum(), 1)
