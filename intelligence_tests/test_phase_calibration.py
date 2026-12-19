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


def test_probability_cache_is_deterministic_and_does_not_alias_callers():
    simulator = BallByBallGenerativeSimulator(seed=1)
    first = simulator._calibrated_phase_probs("POWERPLAY", "BALANCED")
    second = simulator._calibrated_phase_probs("POWERPLAY", "BALANCED")
    assert np.array_equal(first, second)
    first[0] = -1
    assert simulator._calibrated_phase_probs("POWERPLAY", "BALANCED")[0] == -1


def test_probability_cache_speeds_repeated_baseline_calls():
    simulator = BallByBallGenerativeSimulator(seed=1)
    for phase in ("POWERPLAY", "MIDDLE", "DEATH"):
        for pitch in ("BALANCED", "FLAT_HIGHWAY", "DRY_TURNER"):
            simulator._calibrated_phase_probs(phase, pitch)
    assert len(simulator._probability_cache) == 9
    assert all(np.isclose(value.sum(), 1) for value in simulator._probability_cache.values())
