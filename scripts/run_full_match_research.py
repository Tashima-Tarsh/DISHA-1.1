"""Durable BBL full-match research execution on the existing training host."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import HistoricalEvidence
from gl_engine.intelligence.full_match_calibration import RateCalibratedDeliveryModel
from gl_engine.intelligence.full_match_evaluation import outcome_metrics
from gl_engine.intelligence.full_match_research import evaluate_fixture, source_document, optimizer_analysis
from gl_engine.intelligence.lineup_research import optimize


def run(args):
    model = load_model(args.model)
    evidence = HistoricalEvidence(json.loads(Path(args.evidence).read_text()))
    calibration = json.loads(Path(args.calibration).read_text())
    if calibration["schema_version"] != "disha.full-match.bbl.calibration.v1":
        raise ValueError("Invalid calibration artifact")
    calibrated = RateCalibratedDeliveryModel(model, calibration["phase_targets"])
    rows = []
    excluded = []
    for match_id in args.matches:
        try:
            document = source_document(args.archive, match_id)
            if max(document["info"]["dates"]) < calibration["cutoff"]:
                raise ValueError("Fixture is not after calibration cutoff")
            result = evaluate_fixture(document, model=calibrated, identity_evidence=evidence,
                                      n_sims=args.simulations, seed=args.seed)
            result["source"] = {"archive": args.archive, "match_id": match_id,
                                "calibration": args.calibration, "cutoff": calibration["cutoff"],
                                "xi_evidence": "SOURCE_LISTED_NOT_INDEPENDENTLY_CONFIRMED"}
            rows.append(result)
        except Exception as exc:
            excluded.append({"match_id": match_id, "error": str(exc)})
    if not rows:
        raise ValueError("No eligible fixtures")
    metrics = outcome_metrics([row["prediction"] for row in rows], [row["observed"] for row in rows])
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x)) + "\n")
    (output / "excluded.json").write_text(json.dumps(excluded, indent=2) + "\n")
    (output / "analyses.json").write_text(json.dumps(rows, indent=2, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x)) + "\n")
    manifest = {"schema_version": "disha.full-match.bbl.research.v1", "status": "RESEARCH_EVALUATED_NOT_CERTIFIED",
                "calibration": calibration, "model": model.artifact, "n_sims": args.simulations, "seed": args.seed,
                "eligible_matches": len(rows), "excluded": excluded,
                "metrics": metrics, "source_archive": args.archive,
                "archive_sha256": hashlib.sha256(Path(args.archive).read_bytes()).hexdigest() if Path(args.archive).is_file() else calibration["source_archive_sha256"],
                "created_at": datetime.now(timezone.utc).isoformat()}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x)) + "\n")
    print(json.dumps({"output": str(output), "eligible": len(rows), "excluded": len(excluded), "metrics": metrics}, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--calibration", required=True)
    parser.add_argument("--matches", nargs="+", required=True)
    parser.add_argument("--simulations", type=int, default=25)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", required=True)
    run(parser.parse_args())
