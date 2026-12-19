"""Chronological development evaluation of player-fantasy dispersion calibration."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gl_engine.intelligence.player_dispersion import apply, coverage, fit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--train-matches", type=int, default=15)
    parser.add_argument("--variant", default="candidate")
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--method", choices=["scale", "additive"], default="scale")
    parser.add_argument("--selection-history", required=True,
                        help="Comma-separated method-selection history, e.g. scale,additive")
    parser.add_argument("--overwrite", action="store_true",
                        help="Explicitly allow replacing an existing output directory")
    parser.add_argument("--competition", required=True)
    parser.add_argument("--gender", required=True)
    parser.add_argument("--format", required=True, dest="match_format")
    args = parser.parse_args()
    raw = args.report.read_bytes()
    source = json.loads(raw)
    if any(source.get(key) != value for key, value in
           (("competition", args.competition), ("gender", args.gender), ("format", args.match_format))):
        raise ValueError("Source report cohort metadata mismatch")
    history = [part.strip() for part in args.selection_history.split(",") if part.strip()]
    if not history or any(method not in ("scale", "additive") for method in history) or args.method not in history:
        raise ValueError("Selection history must include valid methods and the selected method")
    rows = sorted(source["rows"], key=lambda row: (row["date"], row["match_id"]))
    ids = [row["match_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate match identity in source report")
    if not 2 <= args.train_matches < len(rows):
        raise ValueError("Chronological train/test split required")
    train, test = rows[:args.train_matches], rows[args.train_matches:]
    if max(r["date"] for r in train) >= min(r["date"] for r in test):
        raise ValueError("Training must precede test")
    variant = args.variant
    for row in rows:
        if variant not in row["metrics"]:
            raise ValueError("Unknown model variant")
    samples = [row["metrics"][variant]["joint_samples"] for row in train]
    ids = [row["metrics"][variant]["player_ids"] for row in train]
    observed = [row["metrics"][variant]["observed_points"] for row in train]
    artifact = fit(samples, ids, observed, method=args.method)
    artifact.update({
        "source_report_sha256": hashlib.sha256(raw).hexdigest(),
        "source_revision": args.source_revision,
        "source_variant": variant,
        "training_match_ids": [row["match_id"] for row in train],
        "test_match_ids": [row["match_id"] for row in test],
        "training_dates": [row["date"] for row in train],
        "test_dates": [row["date"] for row in test],
        "training_cutoff": max(row["date"] for row in train),
        "cutoff": max(row["date"] for row in test),
        "competition": args.competition, "gender": args.gender, "format": args.match_format,
        "candidate_methods_evaluated": history,
        "method_selection_performed": len(history) > 1,
        "confirmation_cohort_used": False,
    })
    result_rows = []
    for row in test:
        values = row["metrics"][variant]
        fitted = apply(values["joint_samples"], values["player_ids"], artifact)
        actual = np.asarray(values["observed_points"], dtype=float)
        raw_intervals = [(v["raw_p10"], v["raw_p90"]) for v in fitted.values()]
        calibrated_intervals = [(v["calibrated_p10"], v["calibrated_p90"]) for v in fitted.values()]
        mean_mae = float(np.mean([abs(v["mean"] - y) for v, y in zip(fitted.values(), actual)]))
        median_mae = float(np.mean([abs(v["median"] - y) for v, y in zip(fitted.values(), actual)]))
        result_rows.append({
            "match_id": row["match_id"], "date": row["date"],
            "raw_coverage": coverage(raw_intervals, actual),
            "calibrated_coverage": coverage(calibrated_intervals, actual),
            "mean_mae": mean_mae, "median_mae": median_mae,
            "mean_width_before": float(np.mean([v["raw_p90"] - v["raw_p10"] for v in fitted.values()])),
            "mean_width_after": float(np.mean([v["calibrated_p90"] - v["calibrated_p10"] for v in fitted.values()])),
        })
    raw_cov = float(np.mean([r["raw_coverage"] for r in result_rows]))
    calibrated_cov = float(np.mean([r["calibrated_coverage"] for r in result_rows]))
    rng = np.random.default_rng(42)
    differences = np.array([r["calibrated_coverage"] - r["raw_coverage"] for r in result_rows])
    ci = np.quantile(differences[rng.integers(0, len(differences), (2000, len(differences)))].mean(axis=1), [.025, .975]).tolist()
    report = {
        "schema_version": "disha.player-dispersion.evaluation.v1",
        "status": "DEVELOPMENT_ONLY_NOT_INDEPENDENT",
        "promotion": False, "independent_confirmation": False,
        "source_report_sha256": hashlib.sha256(raw).hexdigest(),
        "source_revision": args.source_revision,
        "variant": variant,
        "method": args.method,
        "candidate_methods_evaluated": history,
        "method_selection_performed": len(history) > 1,
        "train_matches": len(train), "test_matches": len(test),
        "train_range": [train[0]["date"], train[-1]["date"]],
        "test_range": [test[0]["date"], test[-1]["date"]],
        "training_match_ids": [row["match_id"] for row in train],
        "test_match_ids": [row["match_id"] for row in test],
        "cutoff": max(row["date"] for row in test),
        "training_cutoff": max(row["date"] for row in train),
        "test_dates": [row["date"] for row in test],
        "competition": args.competition, "gender": args.gender, "format": args.match_format,
        "raw_mean_coverage": raw_cov,
        "calibrated_mean_coverage": calibrated_cov,
        "mean_match_coverage_change": float(differences.mean()),
        "match_coverage_change_ci95": ci,
        "mean_mae": float(np.mean([r["mean_mae"] for r in result_rows])),
        "median_mae": float(np.mean([r["median_mae"] for r in result_rows])),
        "mean_width_before": float(np.mean([r["mean_width_before"] for r in result_rows])),
        "mean_width_after": float(np.mean([r["mean_width_after"] for r in result_rows])),
        "acceptance": {
            "coverage_target": [0.75, 0.90],
            "coverage_pass": 0.75 <= calibrated_cov <= 0.90,
            "mean_forecast_unchanged": True,
            "confirmation_cohort_used": False,
            "method_selection_uncertainty_included": False,
            "coverage_pass_is_post_selection_development": len(history) > 1,
        },
        "rows": result_rows,
    }
    if args.output_dir.exists() and not args.overwrite:
        raise ValueError("Output directory exists; use a new directory or --overwrite")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "player-dispersion-artifact.json").write_text(json.dumps(artifact, indent=2, allow_nan=False))
    (args.output_dir / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}))


if __name__ == "__main__":
    main()
