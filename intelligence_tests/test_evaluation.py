import numpy as np
import pytest

from gl_engine.intelligence.evaluation import match_bootstrap_log_loss


def test_match_bootstrap_is_deterministic_and_preserves_cluster_sign():
    labels = np.array([0, 0, 0, 0])
    matches = np.array(["a", "a", "b", "b"])
    baseline = np.tile([.5, .5], (4, 1))
    candidate = np.tile([.9, .1], (4, 1))
    first = match_bootstrap_log_loss(candidate, labels, matches, baseline, repetitions=100)
    second = match_bootstrap_log_loss(candidate, labels, matches, baseline, repetitions=100)
    assert first == second
    assert first["mean_delta_log_loss"] == pytest.approx(-np.log(.9) + np.log(.5))
    assert first["ci95"][1] < 0
    assert first["bootstrap_fraction_improved"] == 1.0
    assert first["match_count"] == 2 and first["delivery_count"] == 4


def test_match_bootstrap_rejects_mismatched_clusters():
    with pytest.raises(ValueError, match="match identity"):
        match_bootstrap_log_loss(np.ones((2, 2)) / 2, [0], ["one"], np.ones((2, 2)) / 2)


def test_match_bootstrap_uses_delivery_weighted_loss_not_match_average():
    labels = np.array([0, 0, 0, 0])
    matches = np.array(["small", "large", "large", "large"])
    baseline = np.tile([.5, .5], (4, 1))
    candidate = np.array([[.9, .1], [.25, .75], [.25, .75], [.25, .75]])
    result = match_bootstrap_log_loss(candidate, labels, matches, baseline, repetitions=10)
    expected = (-np.log(.9) + 3 * -np.log(.25)) / 4 + np.log(.5)
    assert result["mean_delta_log_loss"] == pytest.approx(expected)
    match_average = (-np.log(.9) + np.log(.5) + (-np.log(.25) + np.log(.5))) / 2
    assert result["mean_delta_log_loss"] != pytest.approx(match_average)


def test_match_bootstrap_requires_multiple_matches():
    with pytest.raises(ValueError, match="two matches"):
        match_bootstrap_log_loss(np.ones((2, 2)) / 2, [0, 1], ["one", "one"], np.ones((2, 2)) / 2)
