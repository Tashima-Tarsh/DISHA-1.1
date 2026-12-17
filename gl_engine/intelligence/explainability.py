"""Bounded TreeSHAP for an existing LightGBM research artifact.

SHAP describes model behavior on a supplied evaluation sample. It is not proof of
accuracy, causality, calibration or scientific promotion.
"""
import hashlib
from pathlib import Path

import numpy as np


def explain_lightgbm(model, features, *, feature_names, max_rows=128, model_sha256=None):
    try:
        import shap
    except ImportError as exc:
        raise RuntimeError("Install the optional explainability dependency shap") from exc
    if not hasattr(model, "predict") or not callable(model.predict):
        raise ValueError("LightGBM model required")
    values = np.asarray(features, dtype=float)
    if values.ndim != 2 or not values.shape[0] or not values.shape[1] or not np.isfinite(values).all():
        raise ValueError("Finite two-dimensional feature matrix required")
    if not isinstance(feature_names, list) or len(feature_names) != values.shape[1] or len(set(feature_names)) != len(feature_names):
        raise ValueError("Unique feature names must match matrix columns")
    if type(max_rows) is not int or not 1 <= max_rows <= 1024:
        raise ValueError("Explainability row budget must be 1-1024")
    values = values[:max_rows]
    import pandas as pd
    frame = pd.DataFrame(values, columns=feature_names)
    explainer = shap.TreeExplainer(model)
    shap_values = np.asarray(explainer.shap_values(frame))
    expected = np.asarray(model.predict(frame))
    if expected.ndim == 1:
        expected = expected[:, None]
    if shap_values.ndim == 2:
        shap_values = shap_values[:, :, None]
    if shap_values.ndim == 3 and shap_values.shape[0] != len(values) and shap_values.shape[-1] == len(values):
        shap_values = np.moveaxis(shap_values, -1, 0)
    if shap_values.shape != (len(values), len(feature_names), expected.shape[1]):
        raise ValueError("Unexpected SHAP output shape")
    if not np.isfinite(shap_values).all():
        raise ValueError("Nonfinite SHAP values")
    mean_abs = np.abs(shap_values).mean(axis=0).mean(axis=1)
    order = np.argsort(-mean_abs)
    return {"status": "MODEL_BEHAVIOR_EXPLANATION_NOT_ACCURACY_OR_CAUSALITY",
            "rows": len(values), "features": len(feature_names), "classes": expected.shape[1],
            "shap_shape": list(shap_values.shape),
            "feature_effects": [{"feature": feature_names[int(index)],
                                 "mean_abs_shap": float(mean_abs[index])}
                                for index in order],
            "model_sha256": model_sha256,
            "sample_sha256": hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest(),
            "explainer": "TreeSHAP",
            "scope": "BOUNDED_EVALUATION_SAMPLE_NOT_INDEPENDENT_MODEL_VALIDATION"}


def explain_artifact(model_path, features_path, *, feature_names=None, max_rows=128):
    """Explain an immutable LightGBM JSON artifact and its checksummed dataset."""
    import lightgbm as lgb
    import pandas as pd
    model_path, features_path = Path(model_path), Path(features_path)
    artifact = __import__("json").loads(model_path.read_bytes())
    model = lgb.Booster(model_str=artifact["booster"])
    names = feature_names or artifact["feature_names"]
    if names != model.feature_name():
        raise ValueError("Artifact and booster feature schemas differ")
    frame = pd.read_parquet(features_path, columns=names).iloc[:max_rows]
    if len(frame) != max_rows and not len(frame):
        raise ValueError("No evaluation rows available")
    return explain_lightgbm(model, frame.to_numpy(dtype=float), feature_names=names,
                            max_rows=max_rows,
                            model_sha256=hashlib.sha256(model_path.read_bytes()).hexdigest())
