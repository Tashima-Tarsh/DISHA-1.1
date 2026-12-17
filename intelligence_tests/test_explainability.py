import numpy as np
import pytest

from gl_engine.intelligence.explainability import explain_lightgbm


def test_tree_shap_is_bounded_and_preserves_provenance():
    lgb = pytest.importorskip("lightgbm")
    shap = pytest.importorskip("shap")
    import pandas as pd
    rng = np.random.default_rng(42)
    frame = pd.DataFrame({"a": rng.normal(size=40), "b": rng.normal(size=40)})
    target = (frame["a"] + frame["b"] > 0).astype(int)
    model = lgb.LGBMRegressor(n_estimators=4, max_depth=3, verbosity=-1).fit(frame, target)
    result = explain_lightgbm(model, frame.to_numpy(), feature_names=["a", "b"], max_rows=8, model_sha256="a" * 64)
    assert result["rows"] == 8 and result["features"] == 2
    assert result["shap_shape"] == [8, 2, 1]
    assert result["model_sha256"] == "a" * 64
    assert result["feature_effects"][0]["mean_abs_shap"] >= result["feature_effects"][1]["mean_abs_shap"]


def test_explainability_rejects_invalid_shapes_and_row_budgets():
    with pytest.raises((ValueError, RuntimeError)):
        explain_lightgbm(object(), [[1]], feature_names=["a"])
    with pytest.raises((ValueError, RuntimeError)):
        explain_lightgbm(object(), [[1]], feature_names=["a"], max_rows=0)
