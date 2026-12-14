import numpy as np

from gl_engine.ball_simulator import BallByBallGenerativeSimulator


def test_phase_rate_calibration_changes_scoring_distribution():
    base = BallByBallGenerativeSimulator(seed=1)
    calibrated = BallByBallGenerativeSimulator(seed=1, phase_rates={"POWERPLAY": {"runs_per_delivery": 2.0}})
    a = base._calibrated_phase_probs("POWERPLAY", "BALANCED")
    b = calibrated._calibrated_phase_probs("POWERPLAY", "BALANCED")
    assert np.isclose(a.sum(), 1) and np.isclose(b.sum(), 1)
    assert not np.array_equal(a, b)
    assert b[1] > a[1]
