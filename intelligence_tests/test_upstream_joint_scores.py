import numpy as np
import pytest

from gl_engine.intelligence.joint_statistics import multivariate_proper_scores


def test_exact_empirical_scores():
    x = np.array([[0., 0.], [2., 0.]])
    result = multivariate_proper_scores(x, [1., 0.], order=1.)
    # E distance to truth = 1; mean pairwise distance = 1.
    assert result["energy_score"] == pytest.approx(.5)
    # Observed difference = mean predicted difference = 1.
    assert result["mean_variogram_score"] == pytest.approx(0.)
    assert result["predictive_validation"] is False


def test_variogram_detects_wrong_joint_dependence():
    positive = [[0., 0.], [2., 2.]]
    negative = [[0., 2.], [2., 0.]]
    assert multivariate_proper_scores(positive, [1., 1.])["mean_variogram_score"] == 0.
    assert multivariate_proper_scores(negative, [1., 1.])["mean_variogram_score"] > 0.
    with pytest.raises(ValueError):
        multivariate_proper_scores([[1., 2.]], [1., 2.])
