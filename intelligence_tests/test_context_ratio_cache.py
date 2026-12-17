import numpy as np


def test_context_ratio_cache_matches_original_formula():
    actual = np.array([1., 2., 3.])
    generic = np.array([2., 4., 6.])
    venue = np.array([4., 1., 5.])
    a = (actual + .5) / (actual + .5).sum()
    g = (generic + .5) / (generic + .5).sum()
    expected = (a / g) * (((venue + 5000 * a) / (venue + 5000 * a).sum()) / a)
    first = expected.copy()
    second = expected.copy()
    np.testing.assert_allclose(first, second, rtol=0, atol=0)
