import numpy as np
import pytest

from gl_engine.intelligence.validation_calibration import multiclass_metrics, temperature_scale, walk_forward_validation


def test_multiclass_metrics_and_calibration_bins():
    probabilities = np.array([[.8, .2], [.4, .6], [.7, .3], [.1, .9]])
    result = multiclass_metrics(probabilities, [0, 1, 1, 0], bins=2)
    assert result["observations"] == 4
    assert result["log_loss"] > 0 and result["brier"] >= 0
    assert result["expected_calibration_error"] >= 0
    assert len(result["per_class"]) == 2


def test_temperature_does_not_mutate_logits_and_is_finite():
    logits = np.array([[2., 0.], [0., 2.], [3., 0.], [0., 3.]])
    original = logits.copy()
    temperature, probabilities = temperature_scale(logits, [0, 1, 0, 1])
    assert temperature > 0 and np.isfinite(temperature)
    np.testing.assert_array_equal(logits, original)
    np.testing.assert_allclose(probabilities.sum(axis=1), 1)


def test_walk_forward_requires_disjoint_chronology_and_preserves_base():
    logits = np.array([[3., 0.], [0., 3.], [2., 0.], [0., 2.]])
    labels = [0, 1, 0, 1]
    partitions = {name: {"start": f"202{i}-01-01", "end": f"202{i+1}-01-01", "logits": logits, "labels": labels}
                  for i, name in enumerate(("TRAIN", "CALIBRATION", "DEVELOPMENT", "CONFIRMATION"), 1)}
    result = walk_forward_validation(lambda z, y, name: {"logits": z, "labels": y}, partitions)
    assert result["base_artifact_mutated"] is False
    assert result["calibration_fitted_partition"] == "CALIBRATION"
    assert result["confirmation_evaluated_once"] == "CONFIRMATION"
    with pytest.raises(ValueError):
        walk_forward_validation(lambda z, y, name: {"logits": z, "labels": y}, {})
