"""Exact SHAP explanations for validated V2 ridge point-target outputs."""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import shap

from common import CANDIDATE, cohort_rows, incumbent_predictions, metric, point_targets, provenance, save


def main():
    candidate = json.load(open(CANDIDATE))
    for cohort in ("male_T20", "female_T20"):
        model = candidate["models"][cohort]
        frame, masks = cohort_rows(cohort)
        names = model["feature_names"]
        train = frame.loc[masks["train"], names]
        test = frame.loc[masks["test"], names]
        background = train.iloc[np.linspace(0, len(train) - 1, min(100, len(train)), dtype=int)]
        explain = test.iloc[np.linspace(0, len(test) - 1, min(256, len(test)), dtype=int)]
        mean = np.asarray(model["scaler_mean"])
        scale = np.asarray(model["scaler_scale"])
        coefficients = np.asarray(model["coef"])
        intercept = np.asarray(model["intercept"])
        report = {
            "schema": "disha.top10.shap-evaluation.v1",
            "cohort": cohort,
            "status": "SHAP_ADDITIVITY_VERIFIED",
            "provenance": provenance(),
            "background": "100 deterministic training-only rows",
            "explanation_rows": len(explain),
            "explainer": "shap.LinearExplainer with Independent masker, interventional perturbation; additivity tolerance 1e-5",
            "outputs": {},
        }
        for target_index, target in enumerate(("points_if_nonbowler", "points_if_bowler"), start=5):
            coef = coefficients[target_index]
            bias = float(intercept[target_index])
            from sklearn.linear_model import LinearRegression
            exact_model = LinearRegression()
            exact_model.coef_ = coef / scale
            exact_model.intercept_ = float(intercept[target_index] - (coef * mean / scale).sum())

            def predict(X):
                values = X.to_numpy(dtype=float) if hasattr(X, "to_numpy") else np.asarray(X, dtype=float)
                return (values - mean) / scale @ coef + bias

            masker = shap.maskers.Independent(background, max_samples=len(background))
            explainer = shap.LinearExplainer(exact_model, masker)
            explanation = explainer(explain)
            expected = predict(explain)
            reconstructed = np.asarray(explanation.base_values).reshape(-1) + explanation.values.sum(axis=1)
            errors = reconstructed - expected
            assert np.allclose(reconstructed, expected, rtol=1e-8, atol=1e-5)
            importance = np.abs(explanation.values).mean(axis=0)
            order = np.argsort(-importance)
            np.savez_compressed(
                os.path.join(os.environ.get("DISHA_TOP10_RESULTS", "/opt/disha-training/top10-results"), f"{cohort}-{target}-shap.npz"),
                values=explanation.values, base_values=explanation.base_values,
                feature_names=np.asarray(names), expected=expected,
                reconstructed=reconstructed,
            )
            report["outputs"][target] = {
                "explained_output": "Unclipped exact ridge output before blending",
                "blend_weight": float(model["blend_weights"][target_index]),
                "candidate_target_index": target_index,
                "max_abs_additivity_error": float(np.abs(errors).max()),
                "rms_additivity_error": float(np.sqrt(np.square(errors).mean())),
                "top_features": [{"feature": names[i], "mean_abs_shap": float(importance[i])} for i in order[:12]],
                "interpretation": "Descriptive attribution under independent feature masking; not causal evidence or a new prediction model",
            }
        save(cohort + "-shap", report)


if __name__ == "__main__":
    main()
