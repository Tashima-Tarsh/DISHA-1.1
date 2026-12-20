"""Reproduce BBL score evidence and freeze chronological winner calibration.

Uses the existing BBL predictor and 25-simulation protocol. No retraining or
score prediction changes. The 2026 confirmation is evaluated only after the
calibration method has been frozen on 2024 calibration and 2025 development.
"""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np

from gl_engine.intelligence.bbl_winner_calibration import (
    APPLY, FIT, metrics, paired_uncertainty, select_calibrator,
)
from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import HistoricalEvidence
from gl_engine.intelligence.full_match_calibration import RateCalibratedDeliveryModel, estimate_phase_targets
from gl_engine.intelligence.full_match_evaluation import outcome_metrics
from gl_engine.intelligence.full_match_research import evaluate_fixture, source_document
from gl_engine.intelligence.upstream_scientific_validation import paired_match_comparison, winner_reliability


def documents(source):
    path = Path(source)
    if path.is_dir():
        files = sorted(path.glob("*.json"))
        for file in files:
            raw = file.read_bytes()
            yield file.stem, json.loads(raw), raw
    else:
        with zipfile.ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if name.endswith(".json"):
                    raw = archive.read(name)
                    yield Path(name).stem, json.loads(raw), raw


def available(document, cutoff):
    dates = document["info"].get("dates", [])
    if not dates:
        raise ValueError("Match date required")
    created = document.get("meta", {}).get("created")
    # Same-day publication and later backfills cannot enter the calibration fit.
    return max(max(dates), created or max(dates)) < cutoff


def evaluation_eligibility(document, partition, *, retrospective_development=False):
    """Completed scorecard creation is an outcome timestamp, not a fixture snapshot.

    The legacy archive has no independently timestamped pre-match evidence.
    Only explicitly labelled calibration/development replay is permitted here.
    Untouched confirmation is handled by a separate provenance-bound protocol.
    """
    if partition == "confirmation":
        return False, "INDEPENDENT_CONFIRMATION_REQUIRES_FROZEN_PROTOCOL_AND_PREMATCH_SNAPSHOT"
    if partition not in ("calibration", "development"):
        raise ValueError("Unknown evaluation partition")
    if not retrospective_development:
        return False, "PREMATCH_SNAPSHOT_NOT_SUPPLIED"
    info = document["info"]
    if not info.get("toss") or not info.get("players"):
        return False, "MISSING_SOURCE_FIXTURE_METADATA"
    return True, "RETROSPECTIVE_SOURCE_XI_TOSS_NOT_INDEPENDENT_PREMATCH_EVIDENCE"


def score_reproduction(path):
    result = json.loads(Path(path).read_bytes())
    if result.get("schema_version") != "disha.full-match.paired-bbl.v1":
        raise ValueError("Unsupported frozen BBL evidence")
    baseline = result["baseline_metrics"]["rows"]
    candidate = result["candidate_metrics"]["rows"]
    if len({row["match_id"] for row in baseline}) != len(baseline):
        raise ValueError("Duplicate incumbent IDs")
    if len({row["match_id"] for row in candidate}) != len(candidate):
        raise ValueError("Duplicate candidate IDs")
    actuals = [{"match_id": row["match_id"], "team_totals": row["team_totals"],
                "winner": row["winner"]} for row in result.get("actuals", [])]
    if not actuals:
        # Legacy frozen rows already contain measured errors/proper scores. Their
        # paired differences are sufficient to reproduce uncertainty, but not to
        # reconstruct individual player trajectories or observed wickets.
        ids = [row["match_id"] for row in baseline]
        if ids != [row["match_id"] for row in candidate]:
            raise ValueError("Frozen match IDs are not aligned")
        differences = np.asarray([b["squared_error"] - a["squared_error"] for a, b in zip(baseline, candidate)])
        rng = np.random.default_rng(42)
        samples = rng.choice(differences, size=(2000, len(differences)), replace=True).mean(axis=1)
        comparison = {"paired_mse_difference": float(differences.mean()),
                      "paired_mse_difference_ci95": np.percentile(samples, [2.5, 97.5]).tolist(),
                      "matches": len(differences), "seed": 42, "repetitions": 2000,
                      "scope": "STORED_AGGREGATE_ROWS_REPRODUCED_NOT_RAW_TRAJECTORIES"}
    else:
        comparison = paired_match_comparison(baseline, candidate, actuals, bootstrap=2000)
    expected = result["paired"]
    for key, actual in (("paired_mse_difference", comparison["paired_mse_difference"]),
                        ("paired_mse_difference_ci95", comparison["paired_mse_difference_ci95"])):
        if key in expected and not np.allclose(actual, expected[key], rtol=0, atol=1e-9):
            raise ValueError("Frozen paired metric mismatch: " + key)
    return comparison


def winner_rows(predictions):
    if not predictions:
        raise ValueError("Winner predictions required")
    return [{"match_id": row["observed"]["match_id"],
             "winner": row["observed"]["winner"],
             "probabilities": row["prediction"]["winner_probabilities"]} for row in predictions]


def interval_metrics(predictions):
    values = []
    for row in predictions:
        for side in ("A", "B"):
            values.append({"match_id": row["observed"]["match_id"],
                           "q05": row["prediction"]["team_totals"][side]["q05"],
                           "q95": row["prediction"]["team_totals"][side]["q95"],
                           "actual": row["observed"]["team_totals"][side]})
    return values


def source_identity(source):
    digest = hashlib.sha256()
    count = 0
    for match_id, document, raw in documents(source):
        # Bind exact scorecard bytes and IDs, independent of directory ordering.
        digest.update(match_id.encode() + b"\0" + hashlib.sha256(raw).digest())
        count += 1
    return count, digest.hexdigest()


def run(args):
    source_count, source_hash = source_identity(args.archive)
    if args.expected_match_count is not None and source_count != args.expected_match_count:
        raise ValueError("BBL source match count mismatch")
    frozen_hash = hashlib.sha256(Path(args.frozen).read_bytes()).hexdigest()
    model_hash = hashlib.sha256(Path(args.model).read_bytes()).hexdigest()
    if args.expected_source_sha256 and source_hash != args.expected_source_sha256:
        raise ValueError("BBL source checksum mismatch")
    if args.expected_model_sha256 and model_hash != args.expected_model_sha256:
        raise ValueError("Frozen model checksum mismatch")
    reproduction = score_reproduction(args.frozen)
    model = load_model(args.model)
    evidence = HistoricalEvidence(json.loads(Path(args.evidence).read_bytes()))
    if evidence.data["as_of"] >= "2024-01-01":
        raise ValueError("Historical evidence is not before calibration cutoff")
    records = []
    seen = set()
    for match_id, document, _ in documents(args.archive):
        if match_id in seen:
            raise ValueError("Duplicate BBL match ID")
        seen.add(match_id)
        info = document.get("info", {})
        if info.get("event", {}).get("name") != "Big Bash League" or info.get("gender") != "male" or info.get("match_type") != "T20":
            raise ValueError("Non-BBL evidence supplied")
        if available(document, "2024-01-01"):
            records.append(document)
    if not records:
        raise ValueError("No available pre-cutoff BBL scorecards")
    if args.retrospective_development:
        # Artifact-wide as_of can include evaluation data; require explicit fit
        # and calibration boundaries, never relabel the artifact timestamp.
        if (model.artifact.get("train_end", "9999") > "2024-01-01" or
                model.artifact.get("calibration_end", "9999") > "2024-01-01"):
            raise ValueError("Model fitting/calibration cutoff is not established before evaluation")
    phase_targets = estimate_phase_targets(records)
    calibrated = RateCalibratedDeliveryModel(model, phase_targets)
    # Predeclared chronological selection/evaluation; 2026 is never used to fit.
    partitions = {"calibration": [], "development": [], "confirmation": []}
    excluded = []
    for match_id, document, _ in documents(args.archive):
        day = max(document["info"]["dates"])
        if day < "2024-01-01":
            continue
        partition = "calibration" if day < "2025-01-01" else "development" if day < "2026-01-01" else "confirmation"
        eligible, reason = evaluation_eligibility(document, partition,
            retrospective_development=args.retrospective_development)
        if not eligible:
            excluded.append({"match_id": match_id, "reason": reason})
            continue
        try:
            document["match_id"] = match_id
            result = evaluate_fixture(document, model=calibrated, identity_evidence=evidence,
                                      n_sims=25, seed=42)
            partitions[partition].append(result)
        except (ValueError, RuntimeError) as exc:
            excluded.append({"match_id": match_id, "reason": str(exc)})
    calibration_rows = winner_rows(partitions["calibration"]) if partitions["calibration"] else []
    development_rows = winner_rows(partitions["development"]) if partitions["development"] else []
    confirmation_rows = winner_rows(partitions["confirmation"]) if partitions["confirmation"] else []
    selected, candidates, criteria = select_calibrator(calibration_rows, development_rows) if calibration_rows and development_rows else ("raw", {"raw": {"artifact": {"method": "raw"}, "status": "NO_FIT_REQUIRED"}}, {"status": "BLOCKED_NO_CHRONOLOGICAL_CALIBRATION_MATCHES", "raw_probabilities_retained": True})
    artifact = candidates[selected]["artifact"]
    report = {"schema_version": "disha.bbl.winner-calibration.v2",
              "status": "RESEARCH_EVALUATED_NOT_CERTIFIED", "competition": "Big Bash League", "gender": "male",
              "source_archive_sha256": source_hash, "source_match_count": source_count,
              "source_digest_protocol": "SORTED_MATCH_ID_NULL_SHA256_RAW_SCORECARD",
              "frozen_evidence_sha256": frozen_hash,
              "model_sha256": model_hash, "model_archive_sha256": model.artifact["archive_sha256"],
              "evidence_sha256": hashlib.sha256(Path(args.evidence).read_bytes()).hexdigest(),
              "score_reproduction": reproduction,
              "evaluation_scope": "RETROSPECTIVE_SOURCE_XI_TOSS" if args.retrospective_development else "PREMATCH_EVIDENCE_NOT_SUPPLIED",
              "independent_confirmation": False,
              "chronology": {"phase_and_evidence_before": "2024-01-01", "winner_calibration": "2024",
                             "development_selection_gate": "2025", "confirmation_no_tuning": "2026"},
              "selection": selected, "selection_criteria": criteria, "candidates": candidates,
              "excluded": excluded, "simulations": 25, "seed": 42,
              "score_predictions_unchanged": True}
    for partition, rows in (("development", development_rows), ("confirmation", confirmation_rows)):
        if not rows:
            report[partition] = {"status": "INSUFFICIENT_EVIDENCE", "matches": 0}
            continue
        raw = APPLY["raw"](rows, FIT["raw"](rows))
        calibrated_probabilities = APPLY[selected](rows, artifact)
        report[partition] = {"matches": len(rows), "raw": metrics(rows, raw),
                             "selected_method": selected, "selected": metrics(rows, calibrated_probabilities),
                             "uncertainty_vs_raw": paired_uncertainty(rows, calibrated_probabilities, raw),
                             "reliability": winner_reliability(
                                 [{"match_id": row["match_id"], "winner_probabilities": dict(zip(("A", "B", "TIE"), p))}
                                  for row, p in zip(rows, calibrated_probabilities)],
                                 [{"match_id": row["match_id"], "winner": row["winner"]} for row in rows]),
                             "score_intervals": interval_metrics(partitions[partition])}
        if partition == "confirmation":
            report[partition]["sample_size_adequacy"] = {
                "matches": len(rows), "minimum_matches_for_winner_go": None,
                "adequate": None,
                "additional_matches_required": None,
                "note": "Assess per-cohort provenance, representativeness and paired uncertainty; no fixed match quota. Archive-only replay is not independent confirmation."}
    # This archive-only reproduction cannot establish independent availability or exposure.
    report["winner_go"] = False
    report["promotion"] = False
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Evidence output is immutable")
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"selected": selected, "winner_go": report["winner_go"],
                      "development": report["development"], "confirmation": {k: v for k, v in report["confirmation"].items() if k not in ("score_intervals", "reliability")}}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "model", "evidence", "frozen", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--retrospective-development", action="store_true", help="Replay only 2024 calibration and 2025 development, never independent confirmation")
    parser.add_argument("--expected-source-sha256")
    parser.add_argument("--expected-match-count", type=int)
    parser.add_argument("--expected-model-sha256")
    run(parser.parse_args())
