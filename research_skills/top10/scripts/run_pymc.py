"""PyMC posterior predictive residual model with held-out diagnostics."""
import hashlib
import json
import os
from pathlib import Path

import arviz as az
import numpy as np
import pandas as pd
import pymc as pm

from common import (
    CANDIDATE, cohort_rows, incumbent_predictions, metric,
    point_targets, provenance, pure_prediction, save,
)


def main():
    candidate = json.load(open(CANDIDATE))
    for cohort in ("male_T20", "female_T20"):
        frame, masks = cohort_rows(cohort)
        model = candidate["models"][cohort]
        reference = incumbent_predictions(candidate, cohort, frame, masks["test"])
        columns = ["player_history_count", "days_since_previous", "batting_first",
                   "competition_known", "venue_known", "career_n", "recent5_n", "recent10_n",
                   "opponent_n", "venue_n", "competition_n", "same_innings_order_n"]
        # Standardize the predictors on train only to preserve scale and avoid leakage.
        train = masks["train"]
        cal = masks["calibration"]
        test = masks["test"]
        Xtr = frame.loc[train, columns].to_numpy(dtype=float)
        Xc = frame.loc[cal, columns].to_numpy(dtype=float)
        Xte = frame.loc[test, columns].to_numpy(dtype=float)
        mean = Xtr.mean(axis=0)
        scale = Xtr.std(axis=0)
        scale[scale < 1e-8] = 1
        Xtr, Xc, Xte = [(x - mean) / scale for x in (Xtr, Xc, Xte)]
        pure_tr = pure_prediction(model, frame, train).mean(axis=1)
        pure_c = pure_prediction(model, frame, cal).mean(axis=1)
        pure_te = pure_prediction(model, frame, test).mean(axis=1)
        ytr = point_targets(frame, train).mean(axis=1) - pure_tr
        yc = point_targets(frame, cal).mean(axis=1) - pure_c
        yte = point_targets(frame, test).mean(axis=1) - pure_te
        # Fixed representative deterministic training subset; all timestamps
        # precede the calibration/test periods and are never resampled by outcome.
        subset = np.linspace(0, len(ytr) - 1, min(1200, len(ytr)), dtype=int)
        Xtr, ytr = Xtr[subset], ytr[subset]
        coords = {"obs_id": np.arange(len(ytr)), "feature": columns}
        with pm.Model(coords=coords) as bayes:
            x = pm.Data("x", Xtr, dims=("obs_id", "feature"))
            y = pm.Data("y", ytr, dims="obs_id")
            intercept = pm.Normal("intercept", mu=0, sigma=50)
            beta = pm.Normal("beta", mu=0, sigma=20, dims="feature")
            sigma = pm.HalfNormal("sigma", sigma=60)
            mu = pm.Deterministic("mu", intercept + pm.math.dot(x, beta), dims="obs_id")
            observed = pm.Normal("residual", mu=mu, sigma=sigma, observed=y, dims="obs_id")
            prior = pm.sample_prior_predictive(draws=50, random_seed=42)
            trace = pm.sample(draws=80, tune=80, chains=2, cores=1,
                              random_seed=42, progressbar=False, nuts_sampler="pymc")
            diagnostics = az.summary(trace, var_names=["intercept", "beta", "sigma"], round_to="none")
            pm.set_data({"x": Xte}, coords={"obs_id": np.arange(len(yte))})
            pm.sample_posterior_predictive(trace, var_names=["mu"], predictions=True,
                                           extend_inferencedata=True, random_seed=42, progressbar=False)
        posterior = trace.predictions["mu"].to_numpy()
        correction = posterior.mean(axis=(0, 1))
        y_points = point_targets(frame, test)
        pure = pure_prediction(model, frame, test)
        blend = np.asarray(model["blend_weights"])
        pred = np.maximum(pure[:, 5:7] + correction[:, None] * blend[5:7], 0)
        raw_pred = reference["candidate"][:, 5:7]
        test_ids = frame.loc[test, "match_id"].to_numpy()
        deltas = []
        for mid in np.unique(test_ids):
            ix = test_ids == mid
            deltas.append(np.abs(pred[ix] - y_points[ix]).mean() - np.abs(raw_pred[ix] - y_points[ix]).mean())
        delta_values = np.asarray(deltas)
        rng = np.random.default_rng(20261221)
        ci = np.quantile(delta_values[rng.integers(0, len(deltas), (2000, len(deltas)))].mean(axis=1), [0.025, 0.975])
        posterior_file = str(Path(os.environ.get("DISHA_TOP10_RESULTS", "/opt/disha-training/top10-results")) / f"{cohort}-pymc-predictions.npz")
        np.savez_compressed(posterior_file, mu=correction, observed=yte, prediction=pred, incumbent=raw_pred)
        report = {
            "schema": "disha.top10.pymc-evaluation.v1",
            "cohort": cohort,
            "status": "IMPROVES_V2_CANDIDATE" if metric(y_points, pred)["mae"] < metric(y_points, raw_pred)["mae"] else "NO_IMPROVEMENT",
            "provenance": provenance(),
            "model": "Normal linear residual model; independent normal priors; two chains; 80 draws/tune per chain",
            "features": columns,
            "train_rows": len(ytr), "calibration_rows": len(yc), "test_rows": len(yte),
            "diagnostics": {
                "max_rhat": float(diagnostics["r_hat"].max()),
                "min_bulk_ess": float(diagnostics["ess_bulk"].min()),
                "min_tail_ess": float(diagnostics["ess_tail"].min()),
                "divergences": int(trace.sample_stats["diverging"].sum()) if "diverging" in trace.sample_stats else None,
                "diagnostic_scope": "Bounded CPU smoke; not full production convergence certification",
            },
            "baseline": metric(point_targets(frame, test), reference["baseline"][:, 5:7]),
            "incumbent_candidate": metric(y_points, raw_pred),
            "candidate": metric(y_points, pred),
            "delta_vs_incumbent": {"mean_mae": float(delta_values.mean()), "ci95": ci.tolist()},
            "prediction_artifact_sha256": hashlib.sha256(open(posterior_file, "rb").read()).hexdigest(),
            "posterior_prediction_file": posterior_file,
            "active_production_binding": False,
        }
        save(cohort + "-pymc", report)


if __name__ == "__main__":
    main()
