"""Calibration & rules verification for Cricsheet-fitted phase priors and dispersion."""
import json
from pathlib import Path
import numpy as np
import pytest

from gl_engine.ball_simulator import BallByBallGenerativeSimulator, OUTCOMES
from gl_engine.official_scoring import RULE_VERSION

PRIORS_PATH = Path(__file__).resolve().parent.parent / "gl_engine" / "data" / "calibrated_phase_priors.json"


def _teams():
    return (
        [{"id": f"a{i}", "role": "BAT" if i < 6 else "BOWL"} for i in range(11)],
        [{"id": f"b{i}", "role": "BOWL"} for i in range(5)],
    )


def _sim_innings_totals(sim, a, b, n):
    totals = []
    for _ in range(n):
        card = sim.simulate_innings(a, b)
        totals.append(sum(card[p["id"]]["conceded"] for p in b))
    return totals


def test_calibrated_phase_priors_artifact_integrity():
    data = json.loads(PRIORS_PATH.read_text(encoding="utf-8"))
    assert data["scoring_rule_version"] == RULE_VERSION
    assert data["outcomes"] == list(OUTCOMES)
    for cohort in ("BBL", "FEMALE_T20_FM", "FEMALE_T20_ALL"):
        assert cohort in data["cohorts"]
        c = data["cohorts"][cohort]
        assert c["matches"] >= 100
        assert "dispersion" in c
        for phase in ("POWERPLAY", "MIDDLE", "DEATH"):
            probs = c["phases"][phase]["probs"]
            assert len(probs) == len(OUTCOMES)
            assert all(p >= 0 for p in probs)
            assert abs(sum(probs) - 1.0) < 1e-4


def test_invalid_cohort_rejected():
    with pytest.raises(ValueError, match="Unknown phase calibration cohort"):
        BallByBallGenerativeSimulator(cohort="NOT_A_COHORT")


def test_bbl_and_fm_women_simulated_innings_match_real_bands_and_spread():
    a, b = _teams()

    # BBL real 2023-26 innings mean = 159.58, train std = 28.1
    bbl_runs = _sim_innings_totals(BallByBallGenerativeSimulator(seed=42, cohort="BBL"), a, b, 250)
    bbl_mean, bbl_std = float(np.mean(bbl_runs)), float(np.std(bbl_runs, ddof=1))
    assert 142.0 <= bbl_mean <= 178.0, f"BBL simulated mean {bbl_mean:.2f} outside [142, 178]"
    assert 22.0 <= bbl_std <= 38.0, f"BBL simulated std {bbl_std:.2f} outside [22, 38]"

    # FM Women T20I real 2023-26 innings mean = 133.98, train std = 31.4
    fmw_runs = _sim_innings_totals(BallByBallGenerativeSimulator(seed=42, cohort="FEMALE_T20_FM"), a, b, 250)
    fmw_mean, fmw_std = float(np.mean(fmw_runs)), float(np.std(fmw_runs, ddof=1))
    assert 118.0 <= fmw_mean <= 156.0, f"FM Women simulated mean {fmw_mean:.2f} outside [118, 156]"
    assert 23.0 <= fmw_std <= 40.0, f"FM Women simulated std {fmw_std:.2f} outside [23, 40]"
    assert bbl_mean > fmw_mean + 12.0


def test_recorded_out_of_sample_dispersion_coverage_passes_band():
    data = json.loads(PRIORS_PATH.read_text(encoding="utf-8"))
    for cohort in ("BBL", "FEMALE_T20_FM"):
        d = data["cohorts"][cohort]["dispersion"]
        for k in ("holdout_inns_cov", "holdout_bat_cov", "holdout_bowl_cov"):
            assert 0.65 <= d[k] <= 0.92, f"{cohort} {k}={d[k]} outside [0.65, 0.92]"
