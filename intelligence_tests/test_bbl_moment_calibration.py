import numpy as np
import pytest

from gl_engine.intelligence.bbl_moment_calibration import calibrate_moments, RUNS

P = np.array([.32, .25, .08, .01, .14, .08, .07, .03, .02])


@pytest.mark.parametrize("target", [.7, 1.5, 2.8])
@pytest.mark.parametrize("free_hit", [True, False])
def test_attainable_moments_and_extras(target, free_hit):
    p = calibrate_moments(P, expected_runs=target, wicket_rate=.05,
                          free_hit=free_hit, strength=1.)
    assert p.sum() == pytest.approx(1.)
    assert (p >= 0).all()
    assert p[7:] == pytest.approx(P[7:])
    legal = p[:7].sum()
    assert p[6] / legal == pytest.approx(0. if free_hit else .05)
    assert (p[:6] @ RUNS + p[7:].sum()) / legal == pytest.approx(target)


def test_zero_strength_preserves_valid_incumbent():
    assert calibrate_moments(P, expected_runs=1.5, wicket_rate=.05, strength=0.) == pytest.approx(P)


def test_strength_blends_legal_ball_moments():
    p = calibrate_moments(P, expected_runs=2.0, wicket_rate=.04, strength=.25)
    legal = P[:7].sum()
    old = (P[:6] @ RUNS + P[7:].sum()) / legal
    assert (p[:6] @ RUNS + p[7:].sum()) / p[:7].sum() == pytest.approx(.75 * old + .25 * 2.)
    assert p[6] / legal == pytest.approx(.75 * P[6] / legal + .25 * .04)


def test_sparse_support_is_not_invented():
    p = calibrate_moments([.4, 0, .4, 0, 0, 0, .1, .1, 0], expected_runs=10,
                          wicket_rate=.1, strength=1.)
    assert p[[1, 3, 4, 5, 8]] == pytest.approx(np.zeros(5))
    assert p.sum() == pytest.approx(1.)


@pytest.mark.parametrize("p", [np.zeros(9), [0,0,0,0,0,0,0,.5,.5], [np.nan]*9])
def test_invalid_inputs_rejected(p):
    with pytest.raises(ValueError):
        calibrate_moments(p, expected_runs=1.5, wicket_rate=.05)
