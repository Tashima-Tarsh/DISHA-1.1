"""Chronological scikit-learn and statsmodels residual-model comparisons."""
import json
import os

import numpy as np
import statsmodels.api as sm
from sklearn.ensemble import HistGradientBoostingRegressor

from common import (
    CANDIDATE, baseline_prediction, clip_points, cohort_rows,
    incumbent_predictions, metric, point_targets, provenance, pure_prediction, save,
)

FEATURES = ["player_history_count", "days_since_previous", "batting_first",
            "competition_known", "venue_known", "career_n", "recent5_n", "recent10_n",
            "opponent_n", "venue_n", "competition_n", "same_innings_order_n"]


def corrected_prediction(pure, correction, blend):
    # Correction estimates the average of non-bowler/bowler point residuals.
    return clip_points(pure[:, 5:7] + np.asarray(correction)[:, None] * blend[5:7])


def main():
    candidate = json.load(open(CANDIDATE))
    for cohort in ("male_T20", "female_T20"):
        frame, masks = cohort_rows(cohort)
        model = candidate["models"][cohort]
        blend = np.asarray(model["blend_weights"])
        reference = incumbent_predictions(candidate, cohort, frame, masks["test"])
        y_train = point_targets(frame, masks["train"])
        y_cal = point_targets(frame, masks["calibration"])
        y_test = point_targets(frame, masks["test"])
        pure_train = pure_prediction(model, frame, masks["train"])
        pure_cal = pure_prediction(model, frame, masks["calibration"])
        pure_test = pure_prediction(model, frame, masks["test"])
        base_test = baseline_prediction(frame, masks["test"])
        X_train = frame.loc[masks["train"], FEATURES].to_numpy(dtype=float)
        X_cal = frame.loc[masks["calibration"], FEATURES].to_numpy(dtype=float)
        X_test = frame.loc[masks["test"], FEATURES].to_numpy(dtype=float)
        train_residual = y_train.mean(axis=1) - pure_train.mean(axis=1)
        cal_residual = y_cal.mean(axis=1) - pure_cal.mean(axis=1)
        # The incumbent's second component is its empirical recent-history prior.
        baseline_cal = baseline_prediction(frame, masks["calibration"]).mean(axis=1)
        baseline_test = base_test.mean(axis=1)
        baseline_cal_residual = baseline_cal - pure_cal.mean(axis=1)
        baseline_test_residual = baseline_test - pure_test.mean(axis=1)
        report = {
            "schema": "disha.top10.classical-evaluation.v2",
            "cohort": cohort,
            "provenance": provenance(),
            "metric_scope": "Both reconstructed conditional point targets; exact V2 blend comparison",
            "methods": {},
        }
        for method in ("scikit_learn", "statsmodels"):
            if method == "scikit_learn":
                learner = HistGradientBoostingRegressor(
                    loss="squared_error", learning_rate=0.04, max_iter=160,
                    max_leaf_nodes=15, l2_regularization=5.0, random_state=42,
                )
                learner.fit(X_train, train_residual)
                cal_correction = learner.predict(X_cal)
                test_correction = learner.predict(X_test)
                artifact = {"algorithm": "HistGradientBoostingRegressor", "max_iter": 160,
                            "max_leaf_nodes": 15, "l2_regularization": 5.0}
            else:
                Xtr = sm.add_constant(X_train, has_constant="add")
                Xc = sm.add_constant(X_cal, has_constant="add")
                Xte = sm.add_constant(X_test, has_constant="add")
                design = sm.OLS(train_residual, Xtr, missing="raise")
                fit = design.fit(cov_type="HC3")
                cal_correction = fit.predict(Xc)
                test_correction = fit.predict(Xte)
                artifact = {"algorithm": "OLS with HC3 covariance", "rank": int(design.rank),
                            "columns": int(design.exog.shape[1]),
                            "condition_number": float(fit.condition_number),
                            "aic": float(fit.aic), "bic": float(fit.bic)}
            variants = {
                "zero": (np.zeros(len(y_cal)), np.zeros(len(y_test))),
                "learner_full": (cal_correction, test_correction),
                "calibration_mean": (np.full(len(y_cal), cal_residual.mean()),
                                      np.full(len(y_test), cal_residual.mean())),
                "learner_shrunk_to_calibration_mean": (
                    0.5 * cal_correction + 0.5 * baseline_cal_residual,
                    0.5 * test_correction + 0.5 * baseline_test_residual),
                "learner_50pct": (0.5 * cal_correction, 0.5 * test_correction),
                "learner_25pct": (0.25 * cal_correction, 0.25 * test_correction),
                "learner_10pct": (0.10 * cal_correction, 0.10 * test_correction),
            }
            evaluated = {}
            for name, (c_cal, c_test) in variants.items():
                prediction_cal = corrected_prediction(pure_cal, c_cal, blend)
                prediction_test = corrected_prediction(pure_test, c_test, blend)
                evaluated[name] = {
                    "calibration": metric(y_cal, prediction_cal),
                    "test": metric(y_test, prediction_test),
                    "prediction_cal": prediction_cal,
                    "prediction_test": prediction_test,
                }
            selected = min(evaluated, key=lambda name: evaluated[name]["calibration"]["mae"])
            chosen = evaluated[selected]
            test_match_ids = frame.loc[masks["test"], "match_id"].to_numpy()
            deltas = []
            for match_id in np.unique(test_match_ids):
                ix = test_match_ids == match_id
                deltas.append(np.abs(chosen["prediction_test"][ix] - y_test[ix]).mean()
                              - np.abs(reference["candidate"][ix][:, 5:7] - y_test[ix]).mean())
            delta_values = np.asarray(deltas)
            rng = np.random.default_rng(20261221)
            bootstrap = delta_values[rng.integers(0, len(delta_values), (2000, len(delta_values)))].mean(axis=1)
            chosen["delta_ci95_vs_incumbent"] = np.quantile(bootstrap, [0.025, 0.975]).tolist()
            chosen["candidate_minus_incumbent_mae"] = float(delta_values.mean())
            report["methods"][method] = {
                "algorithm": artifact,
                "feature_names": FEATURES,
                "selected_variant": selected,
                "selection_scope": "Calibration MAE only; no test selection",
                "variants": {k: {a: v[a] for a in ("calibration", "test")} for k, v in evaluated.items()},
                "baseline": metric(y_test, base_test),
                "incumbent_candidate": metric(y_test, reference["candidate"][:, 5:7]),
                "status": "IMPROVES_V2_CANDIDATE" if chosen["test"]["mae"] < metric(y_test, reference["candidate"][:, 5:7])["mae"] else "NO_IMPROVEMENT",
                "chosen_delta": {k: chosen[k] for k in ("candidate_minus_incumbent_mae", "delta_ci95_vs_incumbent")},
            }
        save(cohort + "-classical", report)


if __name__ == "__main__":
    main()
