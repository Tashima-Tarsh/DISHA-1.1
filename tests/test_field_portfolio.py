import numpy as np
import pytest

from gl_engine.intelligence.field_portfolio import choose, events, thresholds, venue_weights
from gl_engine.intelligence.generated_contest import GeneratedField


def test_field_reserves_seats_and_counts_tied_tenth():
    rosters = np.tile(np.arange(11), (11, 1))
    field = GeneratedField(rosters, np.arange(11), (np.arange(11)+1)%11, 11)
    x = np.arange(11)[None, :]
    single, multi = thresholds(field, x, 3)
    assert single[0, 1] == 57
    assert np.isneginf(multi[0, 1])
    assert multi[0, 0] == 67.5
    flags = events(np.array([[57.]]), single)
    assert flags["top_10"][0] and not flags["sole_first"][0]


def test_ties_with_self_and_opponents():
    scores = np.array([[11, 10, 11, 8], [11, 9, 9, 7]])
    flags = events(scores, np.array([[10, 9]]*4))
    assert flags["sole_first"].tolist() == [False, False, True, False]
    assert flags["tied_first"].tolist() == [True, True, False, False]
    assert flags["top_10"].tolist() == [True, True, True, False]


def test_portfolio_adds_coverage_and_rejects_impossible_overlap():
    scores = np.array([[20, 0], [19, 0], [0, 12]])
    masks = np.array([[1,1,0],[1,1,0],[0,1,1]])
    limits = np.array([[15, 10]]*2)
    chosen = choose(scores, masks, limits, limits, 2, 1, np.array([.5,.5]))
    assert chosen["portfolio"] == [0, 2]
    with pytest.raises(ValueError, match="diverse"):
        choose(scores, masks, limits, limits, 2, 0, np.array([.5,.5]))


def test_venue_weights_use_separate_bands_and_require_support():
    weights = venue_weights([170, 171, 200, 201], [160, 180, 220, 225])
    np.testing.assert_allclose(weights, [.25, .125, .125, .5])
    with pytest.raises(ValueError, match="support"):
        venue_weights([170, 175], [210])


def test_optimizer_separates_audit_and_selection():
    from gl_engine.intelligence.bbl_gl_joint import optimize_joint
    ids = [str(i) for i in range(22)]
    rows = [dict(id=pid, name=pid, role=["WK", "BAT", "AR", "BOWL"][i % 4],
                 side="AB"[i % 2], credits=8, eligible=i < 14, source="fixture",
                 ownership=50, captain_ownership=None, vice_ownership=None)
            for i, pid in enumerate(ids)]
    rules = dict(source="fixture", credit_budget=100, captain_multiplier=2,
                 vice_multiplier=1.5, max_per_side=7,
                 role_limits={r: [1, 6] for r in ["WK", "BAT", "AR", "BOWL"]})
    x = np.random.default_rng(2).integers(0, 100, (30, 22))

    def run():
        return optimize_joint(x, ids, rows, rules, credit_policy="EXPLICIT",
                              allow_missing_ownership=True, objective="top_10",
                              contest_simulation={"spots": 100, "seed": 45},
                              compare_portfolio={"size": 2, "max_overlap": 10})

    first = run()
    x[20:] = 0
    second = run()
    assert first["rank_probability_calibrated"] is False
    assert first["ordered_pairs_screened"] == (364 - 2) * 110  # exclude rosters missing AR or BOWL
    for key, item in second["objectives"].items():
        assert item["opponents"] + len(item["teams"]) == 100
        assert item["audit_counts"] == dict(sole_first=0, tied_first=10, top_10=10)
        for old, new in zip(first["objectives"][key]["teams"], item["teams"]):
            assert all(old[k] == new[k] for k in ["xi", "captain", "vice_captain"])
