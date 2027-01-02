"""Regression tests for 4-cohort winning-score calibration and BBL per-role bias fix."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.ceiling_ranker import (
    apply_role_bias_calibration,
    load_winning_score_calibration,
    predict_dream_team_winning_score,
)


def test_all4_cohorts_winning_score_calibrated_and_accurate():
    data = load_winning_score_calibration()
    assert set(("BBL", "FEMALE_T20_FM", "MALE_ODI", "FEMALE_ODI")).issubset(data["cohorts"].keys())

    # Today's THU vs SCO (2027-01-02): 160-8 + 72-10 = 232 runs, 18 wkts, actual DT = 1,148
    thu = predict_dream_team_winning_score("BBL", expected_total_runs=232, expected_total_wickets=18)
    assert abs(thu["predicted_dt_score"] - 1148.0) < 30.0
    assert thu["p10_p90"][0] <= 1148.0 <= thu["p10_p90"][1]
    assert thu["heldout_mae"] < 80.0

    # Male ODI 50-over check (e.g., 550 runs, 15 wkts)
    odi = predict_dream_team_winning_score("MALE_ODI", expected_total_runs=550, expected_total_wickets=15)
    assert 1400.0 <= odi["predicted_dt_score"] <= 1700.0
    assert odi["heldout_mae"] < 100.0
    assert 0.75 <= odi["heldout_p10_p90_cov"] <= 0.85

    # Female T20I & Female ODI sanity checks
    wt20 = predict_dream_team_winning_score("FEMALE_T20_FM", expected_total_runs=270, expected_total_wickets=13)
    assert 1000.0 <= wt20["predicted_dt_score"] <= 1250.0
    wodi = predict_dream_team_winning_score("FEMALE_ODI", expected_total_runs=480, expected_total_wickets=15)
    assert 1300.0 <= wodi["predicted_dt_score"] <= 1650.0


def test_apply_role_bias_calibration_fixes_anti_batter_skew():
    raw = np.array([[33.8, 53.8, 59.4, 33.8]], dtype=float)
    roles = ["BAT", "AR", "BOWL", "WK"]
    fixed = apply_role_bias_calibration(raw, roles, cohort="BBL")
    # Original array untouched
    assert raw[0, 0] == 33.8
    # BAT/WK receive +10.08, AR +4.30, BOWL +5.56
    assert abs(fixed[0, 0] - 43.88) < 1e-2
    assert abs(fixed[0, 1] - 58.10) < 1e-2
    assert abs(fixed[0, 2] - 64.96) < 1e-2
    assert abs(fixed[0, 3] - 43.88) < 1e-2
    # Non-BBL cohorts remain unchanged
    other = apply_role_bias_calibration(raw, roles, cohort="MALE_ODI")
    assert np.array_equal(other, raw)
