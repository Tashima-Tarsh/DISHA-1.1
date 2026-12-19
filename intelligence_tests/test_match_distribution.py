import numpy as np
import pytest

from gl_engine.intelligence.match_distribution import apply, coverage, fit


def test_additive_interval_calibration_improves_coverage_without_mean_change():
    rng = np.random.default_rng(42)
    train = [{"samples": rng.normal(100, 10, 100), "observed": float(abs(rng.normal(100, 20)))}
             for _ in range(12)]
    test = [{"samples": rng.normal(100, 10, 100), "observed": float(abs(rng.normal(100, 20)))}
            for _ in range(30)]
    artifact = fit(train, target="team_total")
    metrics = coverage(test, artifact)
    assert metrics["calibrated_coverage"] >= metrics["raw_coverage"]
    assert 0 <= metrics["calibrated_coverage"] <= 1
    assert artifact["mean_forecast_unchanged"] is True
    assert artifact["joint_distribution_calibrated"] is False
    for record in test:
        value = apply(record["samples"], artifact, observed=record["observed"])
        assert value["mean_forecast_unchanged"] is True
        assert value["calibrated_p10"] <= value["calibrated_p90"]
        assert value["calibrated_p10"] >= 0


def test_invalid_records_and_target_are_rejected():
    with pytest.raises(ValueError, match="target"):
        fit([{"samples": [1, 2], "observed": 1}, {"samples": [1, 2], "observed": 2}], target="unknown")
    with pytest.raises(ValueError, match="Invalid"):
        fit([{"samples": [1, 2], "observed": float("nan")}, {"samples": [1, 2], "observed": 3}], target="wickets")
    with pytest.raises(ValueError, match="Unsupported"):
        apply([1, 2, 3], {"version": "bad", "status": "bad"})
