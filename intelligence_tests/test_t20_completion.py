"""Completion tests: reduced overs, Super Over, pitch uncertainty, scenarios,
conflict labels, modelled-ownership trump. Controlled fixtures only."""
import numpy as np
import pytest

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.joint_statistics import label_pair_relationships, trump_scores
from gl_engine.intelligence.scenario_classifier import classify_innings

IDS = [f"p{i}" for i in range(22)]
XI_A = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
XI_B = [{"id": f"b{i}", "role": "BOWL"} for i in range(11)]


def _ledger(n_legal, wicket_balls=(), runs_per_ball=1):
    out, runs, wkts = [], 0, 0
    for b in range(1, n_legal + 1):
        rb, wb = runs, wkts
        if b in wicket_balls:
            wkts += 1
        else:
            runs += runs_per_ball
        out.append({"legal_before": b - 1, "legal_after": b, "runs_before": rb, "wickets_before": wb,
                    "runs_after": runs, "wickets_after": wkts, "outcome": "W"})
    return out


def test_scenario_windows_and_labels():
    r = classify_innings(_ledger(120, wicket_balls=(100, 101, 102)), target=121)
    assert r["windows"]["first_60_legal_balls"]["runs"] == 60
    assert "death_collapse" in r["labels"] and "consecutive_wickets" in r["labels"]
    r2 = classify_innings(_ledger(120, runs_per_ball=2), target=999)
    assert "middle_acceleration" in r2["labels"] or "death_acceleration" in r2["labels"]
    r3 = classify_innings(_ledger(6, wicket_balls=(1, 2, 3)))
    assert r3["windows"]["first_6_legal_balls"]["wickets"] == 3


def test_reduced_overs_and_max_wickets():
    sim = BallByBallGenerativeSimulator(seed=1)
    trace = {"bowling_overs": [], "dismissals": []}
    sim.simulate_innings(XI_A, XI_B, trace=trace, max_overs=5)
    assert trace["legal_balls"] <= 30
    with pytest.raises(ValueError):
        sim.simulate_innings(XI_A, XI_B, max_overs=25)
    with pytest.raises(ValueError):
        sim.simulate_innings(XI_A, XI_B, max_wickets=11)


def test_super_over_ends_at_two_wickets_or_six_balls():
    sim = BallByBallGenerativeSimulator(seed=5)
    r = sim.play_super_over(XI_A, XI_B, XI_B, XI_A)
    assert r["winner"] in ("A", "B", "DRAW")
    for side in (r["first"], r["second"]):
        assert side["wickets"] <= 2


def test_pitch_uncertainty_sampling_recorded():
    sim = BallByBallGenerativeSimulator(seed=11)
    res = sim.simulate_match_samples(XI_A, XI_B, n_sims=6, pitch_weights={"BALANCED": 0.5, "FLAT_HIGHWAY": 0.5})
    assert res["samples"].shape == (6, 22)
    with pytest.raises(ValueError):
        sim.simulate_match_samples(XI_A, XI_B, n_sims=2, pitch_weights={"X": -1.0})


def test_labels_and_trump_modelled():
    rng = np.random.default_rng(0)
    x = rng.normal(50, 10, size=(400, 22)); x[:, 1] = x[:, 0] * 1.3
    roles = {p: "BAT" for p in IDS}; teams = {p: ("A" if i < 11 else "B") for i, p in enumerate(IDS)}
    lab = label_pair_relationships(IDS, x, roles=roles, teams=teams)
    by = {(p["player_a"], p["player_b"]): p for p in lab["pairs"]}
    assert by[("p0", "p1")]["label"] == "strong_positive" and by[("p0", "p1")]["context"]["same_team"]
    own = {p: 0.05 for p in IDS}; own["p0"] = 0.9; own["p1"] = 0.01
    t = trump_scores(IDS, x, own)
    assert t["ownership_source"] == "MODELLED_ASSUMPTION_NOT_OBSERVED"
    assert t["players"]["p1"]["trump"] is True and t["players"]["p0"]["trump"] is False  # high own blocks trump
    with pytest.raises(ValueError):
        trump_scores(IDS, x, {"p0": 0.1})
