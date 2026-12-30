"""Fit a contest-level duplication target on the 20 archived Hero11 summaries.

All contests on one fixture are held out together. The fitted target measures
aggregate duplication only, not the exact joint field or future rank odds.
"""
import hashlib
import json
from pathlib import Path

import numpy as np


def fit(source):
    doc = json.loads(source)
    records = doc["matches_summary"]
    x = np.asarray([r["contest_feats"] for r in records], float)
    y = np.asarray([r["dup_rate"] for r in records], float)
    groups = np.array([r["match"].split("_Rs")[0] for r in records])
    def regress(mask):
        means, scales = x[mask].mean(0), x[mask].std(0)
        scales = np.where(scales > 0, scales, 1.)
        z = (x[mask] - means) / scales
        coef = np.linalg.solve(z.T @ z + 2 * np.eye(x.shape[1]), z.T @ (y[mask] - y[mask].mean()))
        return means, scales, coef, float(y[mask].mean())
    folds = []
    for group in sorted(set(groups)):
        test = groups == group
        mu, sd, coef, intercept = regress(~test)
        pred = np.clip((x[test] - mu) / sd @ coef + intercept, 0, 1)
        folds.append(dict(fixture=group, contests=int(test.sum()), mae=float(abs(y[test]-pred).mean()),
                          baseline_mae=float(abs(y[test]-intercept).mean()),
                          mse=float(((y[test]-pred)**2).mean()), baseline_mse=float(((y[test]-intercept)**2).mean())))
    metrics = {k: float(np.mean([f[k] for f in folds])) for k in ("mae","baseline_mae","mse","baseline_mse")}
    mu, sd, coef, intercept = regress(np.ones(len(y), bool))
    return dict(schema="disha.hero11-field-duplication.v1", through="2026-12-29",
                source_sha256=hashlib.sha256(source).hexdigest(), contests=len(y), fixtures=len(folds),
                entries=doc["total_real_teams"], spots_range=[min(r["parsed"] for r in records),max(r["parsed"] for r in records)],
                intercept=intercept, means=mu.tolist(), scales=sd.tolist(), coef=coef.tolist(),
                heldout=metrics, folds=folds, eligible=metrics["mae"]<metrics["baseline_mae"] and metrics["mse"]<metrics["baseline_mse"])


if __name__ == "__main__":
    source = Path("gl_engine/data/duplication_model_v3.json").read_bytes()
    print(json.dumps(fit(source), sort_keys=True, indent=2))
