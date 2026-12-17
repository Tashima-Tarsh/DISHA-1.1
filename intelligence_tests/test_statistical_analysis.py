import numpy as np
import pytest

from gl_engine.intelligence.statistical_analysis import ks_drift, missingness, pca_svd, population_stability_index


def test_pca_svd_reconstructs_low_rank_data_and_variance():
    data = np.array([[1., 2.], [2., 4.], [3., 6.], [4., 8.]])
    result = pca_svd(data, components=1)
    assert result["explained_variance_ratio"][0] == pytest.approx(1.0)
    assert result["reconstruction_rmse"] == pytest.approx(0.0, abs=1e-12)
    assert result["components"][0][1] == pytest.approx(result["components"][0][0] * 2)


def test_missingness_and_incomplete_feature_reporting():
    result = missingness([[1., np.nan], [2., 3.]])
    assert result["missing_fraction"] == .25
    pca = pca_svd([[1., np.nan], [2., 3.], [3., 4.]])
    assert pca["complete_features"] == 1 and pca["dropped_incomplete_features"] == 1


def test_drift_statistics_distinguish_samples_and_empty_bins():
    result = ks_drift([1, 2, 3, 4], [1, 2, 3, 4])
    assert result["statistic"] == 0 and result["reject_equal_distribution"] is False
    shifted = ks_drift([1, 2, 3, 4], [100, 101, 102, 103])
    assert shifted["statistic"] == 1
    assert population_stability_index(range(100), range(100))["psi"] == pytest.approx(0.0)
    assert population_stability_index([1, 2, 3, 4], [100, 101, 102, 103], bins=3)["psi"] is None


def test_invalid_inputs_fail_closed():
    with pytest.raises(ValueError):
        pca_svd([])
    with pytest.raises(ValueError):
        ks_drift([1, np.nan], [1, 2])
    with pytest.raises(ValueError):
        population_stability_index([1, 2], [1, 2], bins=1)
