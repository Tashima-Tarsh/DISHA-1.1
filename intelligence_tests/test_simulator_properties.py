import numpy as np
import pytest
from hypothesis import given, strategies as st

from gl_engine.ball_simulator import BallByBallGenerativeSimulator


@given(phase=st.sampled_from(("POWERPLAY", "MIDDLE", "DEATH")),
       pitch=st.sampled_from(("BALANCED", "FLAT_HIGHWAY", "DRY_TURNER")),
       rate=st.floats(min_value=0.1, max_value=10, allow_nan=False, allow_infinity=False))
def test_phase_probabilities_remain_finite_normalized(phase, pitch, rate):
    simulator = BallByBallGenerativeSimulator(seed=42, phase_rates={phase: {"runs_per_delivery": rate}})
    p = simulator._calibrated_phase_probs(phase, pitch)
    assert p.shape == (9,)
    assert np.isfinite(p).all()
    assert (p >= 0).all()
    assert np.isclose(p.sum(), 1)
    p[0] = 0
    assert simulator._calibrated_phase_probs(phase, pitch)[0] == 0
