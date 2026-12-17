import numpy as np

from scripts.evaluate_frozen_phase_cohort import _bootstrap_metrics


def test_paired_bootstrap_has_correct_adjustment_sign():
    labels = np.array([0, 0])
    original = np.full((2, 9), 1 / 9)
    adjusted = original.copy()
    adjusted[:, 0] = .9
    adjusted[:, 1:] = .1 / 8
    result = _bootstrap_metrics(original, adjusted, labels, ["m1", "m2"], repetitions=20)
    assert result["log_loss_difference_ci95"][1] < 0
    assert result["brier_difference_ci95"][1] < 0
