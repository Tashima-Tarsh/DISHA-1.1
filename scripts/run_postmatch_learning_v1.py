"""Run the generalized post-match learning pipeline for one completed match."""
import argparse
from pathlib import Path
import json

from gl_engine.intelligence.postmatch_learning import (
    build_learning_record,
    fit_residual_calibration,
    training_observations,
)


def load_json(path):
    return json.loads(Path(path).read_text()) if path else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--forecast")
    parser.add_argument("--actual-performances")
    parser.add_argument("--match-id")
    parser.add_argument("--contest-lock-at")
    parser.add_argument("--result-at")
    parser.add_argument("--observed-at")
    parser.add_argument("--history-dir")
    parser.add_argument("--fit-before")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    evidence = load_json(args.evidence)
    forecast = load_json(args.forecast)
    actual = load_json(args.actual_performances)
    record = build_learning_record(
        evidence,
        args.reference,
        frozen_forecast=forecast,
        actual_performances=actual,
        match_id=args.match_id,
        contest_lock_at=args.contest_lock_at,
        result_at=args.result_at,
        observed_at=args.observed_at,
    )
    history = []
    if args.history_dir:
        for path in sorted(Path(args.history_dir).glob("*.json")):
            candidate = json.loads(path.read_text())
            if candidate.get("schema") == "disha.postmatch.learning.v1":
                history.append(candidate)
    observations = training_observations([record])
    calibration = fit_residual_calibration(history, fit_before=args.fit_before)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "learning-record.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    (out / "training-observations.jsonl").write_text(
        "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in observations)
    )
    (out / "residual-calibration.json").write_text(
        json.dumps(calibration, indent=2, allow_nan=False) + "\n"
    )
    summary = {
        "schema": "disha.postmatch.run-summary.v1",
        "match_id": record["match_id"],
        "match_identity_status": record["match_identity_status"],
        "training_eligibility": record["training_eligibility"],
        "exported_training_observations": len(observations),
        "historical_records_considered": len(history),
        "residual_calibration_status": calibration["status"],
        "eligible_as_pre_match_feature": False,
        "rank_calibration_status": record["rank_calibration_status"],
    }
    (out / "run-summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
