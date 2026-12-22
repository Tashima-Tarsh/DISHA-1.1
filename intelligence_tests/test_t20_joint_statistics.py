import numpy as np
import pytest
from gl_engine.intelligence.joint_statistics import (
    combinatorial_counts, conditional_pair_report, joint_pair_report,
    joint_quantiles, joint_triple_report, lineup_trajectory_scores, spearman_matrix)

IDS = [f"p{i}" for i in range(22)]

@pytest.fixture
def samples():
    rng = np.random.default_rng(7)
    x = rng.normal(50, 10, size=(400, 22))
    x[:, 1] = x[:, 0] * 1.5 + rng.normal(0, 1, 400)  # strong pair
    x[:, 3] = -x[:, 2]                               # perfect negative
    x[:, 5] = 42.0                                   # constant column
    return x

def test_counts(samples):
    c = combinatorial_counts()
    assert c == {"pairs": 231, "triples": 1540, "ordered_c_vc_pool": 462, "ordered_c_vc_within_xi": 110}

def test_pairs_pearson_spearman_constant(samples):
    r = joint_pair_report(IDS, samples)
    assert r["pair_count"] == 231
    by = {(p["player_a"], p["player_b"]): p for p in r["pairs"]}
    assert by[("p0", "p1")]["correlation"] > 0.9
    assert by[("p2", "p3")]["correlation"] < -0.99
    assert by[("p0", "p5")]["correlation"] is None  # constant -> undefined, not 0
    assert by[("p0", "p5")]["spearman"] is None
    assert by[("p0", "p1")]["spearman"] > 0.9

def test_tail_lift(samples):
    thr = {p: float(np.quantile(samples[:, i], 0.9)) for i, p in enumerate(IDS)}
    r = joint_pair_report(IDS, samples, thresholds=thr)
    by = {(p["player_a"], p["player_b"]): p for p in r["pairs"]}
    assert by[("p0", "p1")]["tail_lift"] > 1.0  # correlated pair beats independence
    assert by[("p0", "p1")]["both_exceed_count"] > 0

def test_triples_and_quantiles(samples):
    t = joint_triple_report(IDS, samples)
    assert t["triple_count"] == 1540
    q = joint_quantiles(IDS, samples)
    assert set(q["quantiles"]) == {"0.5", "0.9", "0.95", "0.99"}
    assert q["quantiles"]["0.99"]["pool_sum"] >= q["quantiles"]["0.5"]["pool_sum"]

def test_conditional_and_lineup_scores(samples):
    mask = samples[:, 0] > np.median(samples[:, 0])
    r = conditional_pair_report(IDS, samples, mask)
    assert r["scenario_draws"] == int(mask.sum()) and r["pair_count"] == 231
    lineup = IDS[:11]
    scores = lineup_trajectory_scores(samples, IDS, lineup, "p0", "p1")
    expect = samples[:, :11].sum(axis=1) + samples[:, 0] + 0.5 * samples[:, 1]
    assert np.allclose(scores, expect)
    with pytest.raises(ValueError):
        lineup_trajectory_scores(samples, IDS, lineup, "p0", "p0")

def test_spearman_ties():
    x = np.array([[1, 1], [2, 2], [2, 2], [3, 3], [4, 5]], dtype=float)
    m = spearman_matrix(x)
    assert m[0][1] == pytest.approx(1.0)
