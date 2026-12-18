"""Paired retrospective BBL development diagnostic; never a confirmation gate.

Run only on a previously opened immutable full-match development report.
Compare incumbent, legacy rate calibrator and versioned moment candidate
using the same source, model, evidence, match IDs, seed and simulation count.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from gl_engine.intelligence.bbl_moment_calibration import METHOD, MomentCalibratedDeliveryModel
from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import HistoricalEvidence
from gl_engine.intelligence.full_match_calibration import RateCalibratedDeliveryModel, estimate_phase_targets
from gl_engine.intelligence.full_match_evaluation import outcome_metrics
from gl_engine.intelligence.full_match_research import evaluate_fixture
from run_bbl_scientific_qualification import documents, available


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive", "model", "evidence", "development-report", "output"):
        parser.add_argument("--" + arg, required=True)
    parser.add_argument("--simulations", type=int, default=128)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.simulations < 128 or (args.limit is not None and args.limit < 1):
        raise ValueError("Require at least 128 trajectories per match and a positive optional limit")
    report = json.loads(Path(args.development_report).read_bytes())
    if report.get("schema_version") != "disha.bbl.full-match-validation.v1" or report.get("cohort") != "FROZEN_80_MATCH_DEVELOPMENT":
        raise ValueError("Only previously opened BBL development evidence is permitted")
    old = {str(row["match_id"]): row for row in report["analyses"]}
    if len(old) != len(report["analyses"]):
        raise ValueError("Duplicate development IDs")
    ids = sorted(old)[:args.limit]
    model = load_model(args.model)
    evidence = HistoricalEvidence(json.loads(Path(args.evidence).read_bytes()))
    cutoff = "2024-01-01"
    if evidence.data["as_of"] >= cutoff:
        raise ValueError("Historical evidence must precede phase calibration cutoff")
    archive = {}
    historical = []
    h = hashlib.sha256()
    for match_id, doc, raw in documents(args.archive):
        if match_id in archive:
            raise ValueError("Duplicate archive identity")
        archive[match_id] = doc
        h.update(match_id.encode() + b"\0" + hashlib.sha256(raw).digest())
        info = doc["info"]
        if info.get("event", {}).get("name") != "Big Bash League" or info.get("gender") != "male" or info.get("match_type") != "T20":
            raise ValueError("Non-BBL archive")
        if available(doc, cutoff):
            historical.append(doc)
    if h.hexdigest() != report.get("source_digest"):
        raise ValueError("Archive does not match development report")
    targets = estimate_phase_targets(historical)
    variants = {"raw": model, "legacy": RateCalibratedDeliveryModel(model, targets),
                METHOD: MomentCalibratedDeliveryModel(model, targets, strength=.25)}
    rows = {name: [] for name in variants}
    exclusions = []
    for mid in ids:
        doc = archive[mid]
        doc["match_id"] = mid

        try:
            from gl_engine.intelligence.population_prior import PopulationColdStart, population_prior
            prior = population_prior()
            if max(doc["info"]["dates"]) <= prior["as_of"]:
                raise ValueError("Population prior postdates fixture")
            paired = {name: evaluate_fixture(doc,
                          model=PopulationColdStart(variant, gender=doc["info"]["gender"],
                                                   resolved_ids=set(doc["info"]["registry"]["people"].values()), prior=prior),
                          identity_evidence=evidence, n_sims=args.simulations, seed=42)
                      for name, variant in variants.items()}
            actual = old[mid]["actual_fantasy"]
            for row in paired.values():
                if set(row["prediction"]["players"]) != set(actual):
                    raise ValueError("Fantasy identities do not match frozen development report")
            for name, row in paired.items():
                row["reconstructed_fantasy_errors"] = [
                    stats["mean"] - actual[pid] for pid, stats in row["prediction"]["players"].items()]
                rows[name].append(row)
        except (ValueError, RuntimeError) as exc:
            exclusions.append({"match_id": mid, "reason": str(exc)})
    if not rows["raw"]:
        raise ValueError("No paired eligible development matches")
    metrics = {}
    for name, records in rows.items():
        metric = outcome_metrics([r["prediction"] for r in records], [r["observed"] for r in records])
        errors = np.array([e for r in records for e in r["reconstructed_fantasy_errors"]])
        metric["reconstructed_fantasy_mae"] = float(np.abs(errors).mean())
        metric["reconstructed_fantasy_rmse"] = float(np.sqrt(np.square(errors).mean()))
        metrics[name] = metric
    result = {"schema_version": "disha.bbl.moment-development.v1",
              "status": "DEVELOPMENT_DIAGNOSTIC_NOT_CONFIRMATION",
              "promotion": False, "winner_go": False, "official_fantasy_ground_truth": False,
              "source_digest": h.hexdigest(), "model_sha256": digest(args.model),
              "evidence_sha256": digest(args.evidence), "development_report_sha256": digest(args.development_report),
              "strength": .25, "phase_cutoff": cutoff, "phase_targets": targets,
              "seed": 42, "simulations_per_match": args.simulations,
              "metrics": metrics, "exclusions": exclusions}
    with Path(args.output).open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({k: {m: v for m, v in value.items() if m != "rows"} for k, value in metrics.items()}))


if __name__ == "__main__":
    main()
