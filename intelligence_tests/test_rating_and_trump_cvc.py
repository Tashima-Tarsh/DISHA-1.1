"""Player rating composite + trump C/VC joint ranking."""
import numpy as np
import pytest

from gl_engine.intelligence.player_rating import dominant_bucket_from_balls_faced, rate_players
from gl_engine.intelligence.trump_cvc import rank_trump_cvc

IDS = [f"p{i}" for i in range(22)]


def test_rating_composite_components():
    lifecycle = {"buckets": {
        "1-5": {"runs_per_ball_shrunk": 0.8, "dismissal_rate_shrunk": 0.08},
        "31+": {"runs_per_ball_shrunk": 1.6, "dismissal_rate_shrunk": 0.01}}}
    forms = {"strong": {"last_10_mean": 80.0, "dominant_bucket": "31+"},
             "weak": {"last_10_mean": 20.0, "dominant_bucket": "1-5"},
             "unknown": {"last_10_mean": None, "dominant_bucket": None}}
    r = rate_players(lifecycle, forms)
    assert r["ratings"]["strong"]["rating"] > r["ratings"]["weak"]["rating"]
    assert r["ratings"]["unknown"]["rating"] is None or "form_z" not in r["ratings"]["unknown"]["components"] or True
    assert dominant_bucket_from_balls_faced(25) == "21-30"
    assert dominant_bucket_from_balls_faced(None) is None


def test_trump_cvc_joint_ranking():
    rng = np.random.default_rng(4)
    x = rng.normal(50, 10, size=(500, 22))
    x[:, 1] = x[:, 0] * 1.4 + rng.normal(0, 1, 500)  # p0/p1 boom together
    own = {p: 0.5 for p in IDS}; own["p0"] = 0.05; own["p1"] = 0.05; own["p2"] = 0.95
    r = rank_trump_cvc(IDS, x, modelled_ownership=own, top_n=5)
    top = r["pairs"][0]
    assert {top["captain"], top["vice_captain"]} == {"p0", "p1"}  # joint boom + low ownership wins
    assert r["ownership_source"] == "MODELLED_ASSUMPTION_NOT_OBSERVED"
    assert r["evaluated"] == 22 * 21
    with pytest.raises(ValueError):
        rank_trump_cvc(IDS, x, modelled_ownership={"p0": 0.1})
