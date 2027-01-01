import math

import pytest

from gl_engine.intelligence.replay_forensics import perfect_cvc, rank_overlap, summarize_errors


def test_recompute_error_metrics_and_weak_baseline():
    result = summarize_errors([
        {"predicted": 50, "actual": 100},
        {"predicted": 75, "actual": 25},
        {"predicted": 10, "actual": 20},
    ])
    assert result["players"] == 3
    assert result["mae"] == pytest.approx(110 / 3)
    assert result["rmse"] == pytest.approx(math.sqrt(5100 / 3))
    assert result["global_mean_baseline_mae"] == pytest.approx(310 / 9)
    assert result["improvement_vs_global_mean"] == pytest.approx(-20 / 9)


def test_perfect_cvc_is_explicit_upper_bound_not_prediction():
    result = perfect_cvc(["a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k"],
                         {name: float(index) for index, name in enumerate("abcdefghijk")}, 50)
    assert result["diagnostic_c"] == "k"
    assert result["diagnostic_vc"] == "j"
    assert result["perfect_cvc_upper_bound"] == 69.5
    assert result["diagnostic_gain"] == 19.5


def test_missing_points_fail_closed_and_overlap_does_not_infer_points():
    with pytest.raises(ValueError):
        perfect_cvc(["a"] * 11, {"a": 10}, 10)
    with pytest.raises(ValueError):
        summarize_errors([{"predicted": 5, "actual": None}])
    assert rank_overlap(["a", "b"], ["b", "c"]) == 1
