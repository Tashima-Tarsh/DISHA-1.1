"""Calibration & rules verification for Cricsheet-fitted phase priors."""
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


def test_calibrated_phase_priors_artifact_integrity():
    data = json.loads(PRIORS_PATH.read_text(encoding="utf-8"))
    assert data["scoring_rule_version"] == RULE_VERSION
    assert data["outcomes"] == list(OUTCOMES)
    for cohort in ("BBL", "FEMALE_T20_FM", "FEMALE_T20_ALL"):
        assert cohort in data["cohorts"]
        c = data["cohorts"][cohort]
        assert c["matches"] >= 100
        for phase in ("POWERPLAY", "MIDDLE", "DEATH"):
            probs = c["phases"][phase]["probs"]
            assert len(probs) == len(OUTCOMES)
            assert all(p >= 0 for p in probs)
            assert abs(sum(probs) - 1.0) < 1e-4


def test_invalid_cohort_rejected():
    with pytest.raises(ValueError, match="Unknown phase calibration cohort"):
        BallByBallGenerativeSimulator(cohort="NOT_A_COHORT")


def test_bbl_and_fm_women_simulated_innings_match_real_bands():
    a, b = _teams()

    # BBL real 2023-26 innings mean = 159.58 (n=132)
    sim_bbl = BallByBallGenerativeSimulator(seed=42, cohort="BBL")
    bbl_runs = [
        sum(sim_bbl.simulate_innings(a, b)[p["id"]]["conceded"] for p in b)
        for _ in range(250)
    ]
    bbl_mean = float(np.mean(bbl_runs))
    assert 142.0 <= bbl_mean <= 176.0, f"BBL simulated mean {bbl_mean:.2f} outside [142, 176]"

    # FM Women T20I real 2023-26 innings mean = 133.98 (n=271)
    sim_fmw = BallByBallGenerativeSimulator(seed=42, cohort="FEMALE_T20_FM")
    fmw_runs = [
        sum(sim_fmw.simulate_innings(a, b)[p["id"]]["conceded"] for p in b)
        for _ in range(250)
    ]
    fmw_mean = float(np.mean(fmw_runs))
    assert 118.0 <= fmw_mean <= 152.0, f"FM Women simulated mean {fmw_mean:.2f} outside [118, 152]"
    assert bbl_mean > fmw_mean + 15.0
