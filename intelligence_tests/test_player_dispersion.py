import numpy as np
import pytest

from gl_engine.intelligence.player_dispersion import apply, coverage, fit


def test_underdispersed_samples_are_widened_without_mean_change():
    rng = np.random.default_rng(42)
    train_samples = [rng.normal(0, 1, (200, 4)) for _ in range(6)]
    train_observed = [rng.normal(0, 3, 4) for _ in range(6)]
    artifact = fit(train_samples, [["a", "b", "c", "d"] for _ in range(6)], train_observed)
    test_samples = rng.normal(0, 1, (300, 4))
    test_observed = rng.normal(0, 3, 4)
    fitted = apply(test_samples, ["a", "b", "c", "d"], artifact)
    raw = coverage([(v["raw_p10"], v["raw_p90"]) for v in fitted.values()], test_observed)
    calibrated = coverage([(v["calibrated_p10"], v["calibrated_p90"]) for v in fitted.values()], test_observed)
    assert raw < calibrated
    assert 0.65 <= calibrated <= 0.95
    for i, pid in enumerate(["a", "b", "c", "d"]):
        assert np.isclose(fitted[pid]["mean"], np.mean(test_samples[:, i]))
        assert fitted[pid]["calibrated_p10"] <= fitted[pid]["calibrated_p90"]
    assert artifact["mean_forecast_unchanged"] is True
    assert artifact["joint_samples_reconstructed"] is False


def test_invalid_alignment_fails_closed():
    with pytest.raises(ValueError, match="align"):
        fit([np.zeros((10, 3))], [["a", "b"]], [[1., 2., 3.]])
    with pytest.raises(ValueError, match="At least two"):
        fit([], [], [])
