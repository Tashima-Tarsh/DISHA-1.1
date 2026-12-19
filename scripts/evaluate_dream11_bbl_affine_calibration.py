"""Bounded affine calibration on retained BBL fantasy forecasts.

Uses only previously exposed reconstructed targets. Never promotes a model.
Run against the retained report and exposure inventory in the existing AWS
research environment; write an immutable output. No new simulations.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def run(report, exposure):
    if report.get("schema_version") != "disha.bbl.full-match-validation.v1":
        raise ValueError("Unexpected retained report schema")
    dates = {}
    for record in exposure["matches"]:
        match_id = str(record["match_id"])
        if match_id in dates or not record.get("dates"):
            raise ValueError("Duplicate or missing fixture date")
        dates[match_id] = min(record["dates"])
    rows = []
    seen = set()
    draws = report["trajectories_per_match"]
    for fixture in report["analyses"]:
        mid = str(fixture["match_id"])
        ids = fixture["player_ids"]
        raw = np.asarray(fixture["samples"], dtype=float)
        if (mid in seen or mid not in dates or len(ids) != 22
                or len(set(ids)) != 22 or raw.shape != (draws, 22)
                or set(fixture["actual_fantasy"]) != set(ids)
                or not np.isfinite(raw).all()):
            raise ValueError("Invalid retained match/identity/sample alignment")
        actual = np.array([fixture["actual_fantasy"][pid] for pid in ids], dtype=float)
        if not np.isfinite(actual).all():
            raise ValueError("Nonfinite reconstructed target")
        seen.add(mid)
        lo, hi = np.quantile(raw, [.1, .9], axis=0)
        rows.append({"mid": mid, "date": dates[mid], "mean": raw.mean(axis=0),
                     "lo": lo, "hi": hi, "actual": actual})
    rows.sort(key=lambda r: (r["date"], r["mid"]))
    if len(rows) < 20:
        raise ValueError("Insufficient retained fixtures")
    # Partition by date, rather than letting same-day matches cross a boundary.
    c1, c2 = rows[int(.4 * len(rows))]["date"], rows[int(.6 * len(rows))]["date"]
    fit = [r for r in rows if r["date"] < c1]
    cal = [r for r in rows if c1 <= r["date"] < c2]
    test = [r for r in rows if r["date"] >= c2]
    if min(map(len, (fit, cal, test))) < 5:
        raise ValueError("Insufficient disjoint dated splits")

    def concat(rows, field):
        return np.concatenate([r[field] for r in rows])

    # Fixed single candidate: least-squares affine shrinkage of the old forecast.
    # Constrain slope to [0, 1] to prevent extrapolative amplification.
    x = concat(fit, "mean")
    y = concat(fit, "actual")
    var = np.mean((x - x.mean()) ** 2)
    if var <= 0:
        raise ValueError("Degenerate training predictions")
    slope = float(np.clip(np.mean((x - x.mean()) * (y - y.mean())) / var, 0, 1))
    intercept = float(y.mean() - slope * x.mean())
    residual = concat(cal, "actual") - (intercept + slope * concat(cal, "mean"))
    q10, q90 = map(float, np.quantile(residual, [.1, .9]))

    def metrics(y, mean, lo, hi):
        return {"n": len(y), "mae": float(np.abs(mean - y).mean()),
                "rmse": float(np.sqrt(np.mean((mean - y) ** 2))),
                "bias": float((mean - y).mean()),
                "coverage_80": float(np.mean((lo <= y) & (y <= hi))),
                "interval_width": float((hi - lo).mean()),
                "interval_score": float(np.mean(hi - lo
                    + 10 * np.maximum(lo - y, 0) + 10 * np.maximum(y - hi, 0)))}

    x = concat(test, "mean")
    y = concat(test, "actual")
    candidate = intercept + slope * x
    baseline = metrics(y, x, concat(test, "lo"), concat(test, "hi"))
    adjusted = metrics(y, candidate, candidate + q10, candidate + q90)
    diffs = np.array([np.mean(np.abs(intercept + slope * r["mean"] - r["actual"])
                                      - np.abs(r["mean"] - r["actual"])) for r in test])
    rng = np.random.default_rng(20261218)
    boot = rng.choice(diffs, (2000, len(diffs)), replace=True).mean(axis=1)
    manifests = {k: [{"match_id": r["mid"], "date": r["date"]} for r in v]
                 for k, v in (("fit", fit), ("calibration", cal), ("test", test))}
    return {"schema_version": "disha.bbl.affine-calibration.v1",
            "scope": "PREVIOUSLY_EXPOSED_RECONSTRUCTED_DEVELOPMENT_ONLY",
            "protocol": "Fixed affine shrinkage on earliest 40%; empirical residual interval on next 20%; final 40% test; same-day groups preserved; no hyperparameter search",
            "splits": manifests, "fit": {"slope": slope, "intercept": intercept,
                                         "residual_q10": q10, "residual_q90": q90},
            "baseline": baseline, "candidate": adjusted,
            "paired_match_bootstrap_mae_delta_95": list(map(float, np.quantile(boot, [.025, .975]))),
            "source_digest": report.get("source_digest"),
            "official_platform_ground_truth": False, "independent_qualification": False,
            "production_promotion": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("retained_report")
    parser.add_argument("exposure_inventory")
    parser.add_argument("output")
    args = parser.parse_args()
    raw = Path(args.retained_report).read_bytes()
    exposure = Path(args.exposure_inventory).read_bytes()
    out = run(json.loads(raw), json.loads(exposure))
    out["input_sha256"] = hashlib.sha256(raw).hexdigest()
    out["exposure_sha256"] = hashlib.sha256(exposure).hexdigest()
    with Path(args.output).open("x") as f:
        json.dump(out, f, indent=2, allow_nan=False)
    print(json.dumps({k: v for k, v in out.items() if k != "splits"}, allow_nan=False))


if __name__ == "__main__":
    main()
