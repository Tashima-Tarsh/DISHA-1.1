"""Remaining-working completion: learned thresholds, empirical resource table,
dew sampling, nonlinear dependence, dismissal-timing conditioning."""
import numpy as np
import pytest

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.joint_statistics import distance_correlation, dismissal_timing_conditional
from gl_engine.intelligence.scenario_classifier import learned_thresholds
from gl_engine.intelligence.venue_conditions import fit_resource_table, revised_target

XI_A = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
XI_B = [{"id": f"b{i}", "role": "BOWL"} for i in range(11)]
IDS = [f"p{i}" for i in range(22)]


def test_learned_thresholds_artifact():
    th = learned_thresholds(artifact_path="config/intelligence/scenario_thresholds.json")
    assert 40 <= th.powerplay_domination_runs <= 70
    assert th.death_accel_runs_per_over >= th.middle_accel_runs_per_over


def test_distance_correlation_nonlinear():
    rng = np.random.default_rng(1)
    a = rng.uniform(-2, 2, 300); b = a ** 2  # nonlinear, Pearson ~0
    assert abs(np.corrcoef(a, b)[0, 1]) < 0.2
    assert distance_correlation(a, b) > 0.45
    assert distance_correlation(a, rng.normal(size=300)) < 0.3


def test_dismissal_timing_conditional():
    x = np.random.default_rng(0).normal(50, 10, size=(100, 22))
    db = {p: np.full(100, 30.0) for p in IDS}; db["p0"] = np.array([5.0] * 50 + [40.0] * 50)
    r = dismissal_timing_conditional(IDS, x, db)
    assert r["per_player"]["p0"]["early_share"] == 0.5 and r["per_player"]["p0"]["status"] == "ok"
    assert r["per_player"]["p1"]["status"] == "insufficient_bucket_counts"


def test_dew_sampling_and_resource_table():
    sim = BallByBallGenerativeSimulator(seed=3)
    res = sim.simulate_match_samples(XI_A, XI_B, n_sims=4, dew_probability=1.0,
                                     pitch_weights={"BALANCED": 1.0}, pitch_weights_dew={"FLAT_HIGHWAY": 1.0})
    assert all(t[0]["conditions"]["dew_sampled"] is True for t in res["traces"])
    assert all(t[0]["conditions"]["pitch_class"] == "FLAT_HIGHWAY" for t in res["traces"])
    with pytest.raises(ValueError):
        sim.simulate_match_samples(XI_A, XI_B, n_sims=2, dew_probability=1.5)
    # revised target arithmetic (standard resource ratio)
    assert revised_target(180, 1.0, 0.5) == 91
    assert revised_target(180, 1.0, 1.0) == 181


def test_resource_table_fits_real_archive():
    from gl_engine.intelligence.venue_conditions import load_documents
    docs = list(load_documents("data/cricsheet/ipl_json.zip"))[:200]
    rt = fit_resource_table(docs)
    tbl = rt["resource_table"]
    assert tbl["20_10"]["resource_fraction"] == pytest.approx(1.0, abs=0.02)
    assert tbl["10_10"]["resource_fraction"] < tbl["15_10"]["resource_fraction"] < tbl["20_10"]["resource_fraction"]  # monotonic in overs


def test_cricsheet_bbl_and_registers_fetched():
    import csv, json
    from pathlib import Path
    from gl_engine.intelligence.venue_conditions import load_documents
    prov = json.loads(Path(".audit/CRICSHEET_SOURCES.json").read_text())
    assert prov["matches_fitted"] >= 1913 and prov["venues"] >= 80
    with open("data/cricsheet/register/people.csv", newline="") as f:
        cols = next(csv.reader(f))
    assert "identifier" in cols and "name" in cols
    assert not any("hand" in c or "style" in c for c in cols)  # source has none - handedness cannot come from Cricsheet
    docs = list(load_documents("data/cricsheet/bbl_json.zip"))
    assert len(docs) == 670
