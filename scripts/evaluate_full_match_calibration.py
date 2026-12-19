"""Chronological full-match team-total and wicket interval calibration."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.bbl_live_research import decode, restore
from gl_engine.intelligence.match_distribution import apply, coverage, fit


def _simulate(prior, prior_data, archive, match_id, alpha, seed=42):
    document = json.loads(archive.read(match_id + ".json"))
    info = document["info"]
    first = info["toss"]["winner"] if info["toss"]["decision"] == "bat" else next(t for t in info["teams"] if t != info["toss"]["winner"])
    second = next(t for t in info["teams"] if t != first)
    ids = [[info["registry"]["people"][name] for name in info["players"][team]] for team in (first, second)]
    xa, aa, ka, oa = prior.prepare(ids[0])
    xb, ab, kb, ob = prior.prepare(ids[1])

    def delivery(*, phase, free_hit, batter_id, bowler_id, **kwargs):
        return prior.frequency.predict(phase, free_hit, batter_id, bowler_id, alpha)

    simulator = BallByBallGenerativeSimulator(seed=seed, delivery_model=delivery,
        match_format="T20", dismissal_model=prior,
        fielding_model=prior.fielding(np.random.default_rng(seed + 1)), wicketkeeper=ka)
    return simulator.simulate_match_samples(xa, xb, n_sims=64,
        bowling_attack_a=aa, bowling_attack_b=ab,
        opportunities={"A": oa, "B": ob}, wicketkeeper_b=kb,
        fielding_xi_a=ids[0], fielding_xi_b=ids[1])


def _per_match(records, artifact, observed_by_match):
    rows = []
    for index, record in enumerate(records):
        value = apply(record["samples"], artifact, observed=observed_by_match[index])
        rows.append({"raw": value["raw_covered"], "calibrated": value["calibrated_covered"]})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-report", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--prior", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--train-matches", type=int, default=15)
    parser.add_argument("--variant", choices=["candidate", "baseline"], default="candidate")
    parser.add_argument("--competition", required=True)
    parser.add_argument("--gender", required=True)
    parser.add_argument("--format", required=True, dest="match_format")
    parser.add_argument("--selection-history", required=True)
    parser.add_argument("--method", choices=["additive", "scale"], default="additive")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    raw = args.source_report.read_bytes()
    source = json.loads(raw)
    if any(source.get(key) != value for key, value in
           (("competition", args.competition), ("gender", args.gender), ("format", args.match_format))):
        raise ValueError("Source report cohort mismatch")
    history = [value.strip() for value in args.selection_history.split(",") if value.strip()]
    if not history or any(value not in ("additive", "scale") for value in history):
        raise ValueError("Invalid selection history")
    rows = sorted(source["rows"], key=lambda row: (row["date"], row["match_id"]))
    ids = [row["match_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate match identity")
    if not 2 <= args.train_matches < len(rows):
        raise ValueError("Chronological train/test split required")
    train, test = rows[:args.train_matches], rows[args.train_matches:]
    if max(row["date"] for row in train) >= min(row["date"] for row in test):
        raise ValueError("Training must precede test")
    prior_data = decode(args.prior.read_bytes())
    prior = restore(prior_data)
    if not hasattr(prior, "frequency"):
        raise ValueError("Invalid BBL prior")
    alpha = prior_data["alpha"] if args.variant == "candidate" else None
    simulated = {}
    with __import__("zipfile").ZipFile(args.archive) as archive:
        for row in rows:
            simulated[row["match_id"]] = _simulate(prior, prior_data, archive, row["match_id"], alpha)
    total_train, total_test = [], []
    wicket_train, wicket_test = [], []
    for row in train:
        result = simulated[row["match_id"]]
        total_train.extend({"samples": result["team_totals"][side], "observed": row["observed_totals"][i]}
                           for i, side in enumerate(("A", "B")))
        wicket_train.extend({"samples": result["wickets"][side], "observed": row["observed_wickets"][i]}
                            for i, side in enumerate(("A", "B")))
    for row in test:
        result = simulated[row["match_id"]]
        total_test.extend({"samples": result["team_totals"][side], "observed": row["observed_totals"][i]}
                          for i, side in enumerate(("A", "B")))
        wicket_test.extend({"samples": result["wickets"][side], "observed": row["observed_wickets"][i]}
                           for i, side in enumerate(("A", "B")))
    total_artifact = fit(total_train, target="team_total", method=args.method)
    wicket_artifact = fit(wicket_train, target="wickets", method=args.method)
    for artifact in (total_artifact, wicket_artifact):
        artifact.update({
            "source_report_sha256": hashlib.sha256(raw).hexdigest(),
            "source_revision": args.source_revision, "variant": args.variant,
            "competition": args.competition, "gender": args.gender, "format": args.match_format,
            "training_matches": len(train),
            "training_observations": len(total_train),
            "training_match_ids": [row["match_id"] for row in train],
            "test_match_ids": [row["match_id"] for row in test],
            "training_dates": [row["date"] for row in train],
            "test_dates": [row["date"] for row in test],
            "training_cutoff": max(row["date"] for row in train),
            "cutoff": max(row["date"] for row in test),
            "candidate_methods_evaluated": history,
        })
    total_metrics = coverage(total_test, total_artifact)
    wicket_metrics = coverage(wicket_test, wicket_artifact)
    test_ids = [row["match_id"] for row in test]
    raw_total_coverage = [apply(simulated[mid]["team_totals"][side], total_artifact,
                                observed=obs["observed_totals"][i])["raw_covered"]
                          for mid, obs in zip(test_ids, test) for i, side in enumerate(("A", "B"))]
    cal_total_coverage = [apply(simulated[mid]["team_totals"][side], total_artifact,
                                observed=obs["observed_totals"][i])["calibrated_covered"]
                          for mid, obs in zip(test_ids, test) for i, side in enumerate(("A", "B"))]
    differences = np.asarray(cal_total_coverage, dtype=float) - np.asarray(raw_total_coverage, dtype=float)
    rng = np.random.default_rng(42)
    match_differences = differences.reshape(-1, 2).mean(axis=1)
    ci = np.quantile(match_differences[rng.integers(0, len(match_differences), (2000, len(match_differences)))].mean(axis=1), [.025, .975]).tolist()
    report = {
        "schema_version": "disha.full-match-calibration.evaluation.v1",
        "status": "DEVELOPMENT_ONLY_NOT_INDEPENDENT",
        "promotion": False, "independent_confirmation": False,
        "source_report_sha256": hashlib.sha256(raw).hexdigest(),
        "source_revision": args.source_revision, "variant": args.variant,
        "method": args.method,
        "competition": args.competition, "gender": args.gender, "format": args.match_format,
        "train_matches": len(train), "test_matches": len(test),
        "training_match_ids": [row["match_id"] for row in train],
        "test_match_ids": test_ids,
        "training_dates": [row["date"] for row in train],
        "test_dates": [row["date"] for row in test],
        "training_cutoff": max(row["date"] for row in train),
        "cutoff": max(row["date"] for row in test),
        "candidate_methods_evaluated": history,
        "team_total_metrics": total_metrics,
        "wicket_metrics": wicket_metrics,
        "team_total_match_coverage_change_ci95": ci,
        "acceptance": {
            "coverage_target": [0.75, 0.90],
            "team_total_coverage_pass": 0.75 <= total_metrics["calibrated_coverage"] <= 0.90,
            "wicket_coverage_pass": 0.75 <= wicket_metrics["calibrated_coverage"] <= 0.90,
            "mean_forecast_unchanged": True,
            "joint_distribution_calibrated": False,
            "confirmation_cohort_used": False,
        },
        "limitations": "Team-total and wicket intervals only; no coherent player joint distribution or fantasy calibration",
        "baseline_reference_mean_total_mae": float(np.mean([row["metrics"]["baseline"]["team_total_mae"] for row in test])),
        "candidate_reference_mean_total_mae": float(np.mean([row["metrics"]["candidate"]["team_total_mae"] for row in test])),
    }
    if args.output_dir.exists() and not args.overwrite:
        raise ValueError("Output directory exists; use a new directory or --overwrite")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, artifact in (("team-total", total_artifact), ("wickets", wicket_artifact)):
        (args.output_dir / f"{name}-artifact.json").write_text(json.dumps(artifact, indent=2, allow_nan=False))
    (args.output_dir / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(json.dumps({key: value for key, value in report.items() if key not in ("rows",)}))


if __name__ == "__main__":
    main()
