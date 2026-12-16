import numpy as np
import pytest

from gl_engine.intelligence.bbl_winner_calibration import (
    APPLY, FIT, metrics, select_calibrator,
)


def rows(n, *, offset=0):
    result = []
    for i in range(n):
        p = 0.2 + 0.6 * ((i + offset) % 10) / 9
        result.append({"match_id": f"m{i+offset}", "probabilities": [p, 1-p, 0.0],
                       "winner": "A" if (i + offset) % 3 else "B"})
    return result


def test_isotonic_requires_separate_adequate_calibration():
    calibration, development = rows(30), rows(20, offset=100)
    with pytest.raises(ValueError, match="isotonic"):
        FIT["isotonic"](calibration)
    selected, candidates, criteria = select_calibrator(calibration, development)
    assert selected == "raw"
    assert candidates["isotonic"]["status"] == "INSUFFICIENT_OR_FAILED"
    with pytest.raises(ValueError, match="overlap"):
        select_calibrator(calibration, calibration)


def test_raw_preserves_distribution_and_metrics_are_finite():
    data = rows(50)
    artifact = FIT["raw"](data)
    p = APPLY["raw"](data, artifact)
    assert np.allclose(p.sum(axis=1), 1)
    assert metrics(data, p)["matches"] == 50
    assert metrics(data, p)["log_loss"] > 0
