"""Bounded BBL full-match/fantasy validation with retained joint matrices.

Uses the existing frozen predictor, 25-trajectory protocol and dated scorer.
Reconstructed scorecard fantasy points are not official HERO11 ground truth.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from datetime import date

from gl_engine.historical_replay import replay_match
from gl_engine.intelligence.bbl_st_as_evidence import aligned_captaincy
from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import HistoricalEvidence
from gl_engine.intelligence.full_match_calibration import RateCalibratedDeliveryModel, estimate_phase_targets
from gl_engine.intelligence.full_match_research import (
    attack_for_side, fixture_parts, opportunity_matrix,
)
from gl_engine.intelligence.full_match_evaluation import validate_trajectory
from gl_engine.intelligence.pipeline import research_match


def source_documents(source):
    from run_bbl_scientific_qualification import documents
    for match_id, document, raw in documents(source):
        yield match_id, document, raw


def compare_joint(samples, player_ids):
    values = np.asarray(samples, dtype=float)
    if values.ndim != 2 or values.shape[1] != 22 or not np.isfinite(values).all():
        raise ValueError("Invalid joint BBL samples")
    correlation = np.corrcoef(values, rowvar=False)
    if not np.isfinite(correlation).all():
        raise ValueError("Degenerate joint correlation")
    return correlation


def run(args):
    model = load_model(args.model)
    evidence = HistoricalEvidence(json.loads(Path(args.evidence).read_bytes()))
    if "as_of" not in model.artifact or "as_of" not in evidence.data:
        raise ValueError("Model and evidence historical cutoffs required")
    records = []
    frozen = json.loads(Path(args.frozen).read_bytes())
    ids = {row["match_id"] for row in frozen["candidate_metrics"]["rows"]}
    source_hash = hashlib.sha256()
    for match_id, document, raw in source_documents(args.archive):
        source_hash.update(match_id.encode() + b"\0" + hashlib.sha256(raw).digest())
        info = document["info"]
        if info.get("event", {}).get("name") != "Big Bash League" or info.get("gender") != "male":
            raise ValueError("Non-BBL source")
        if match_id in ids:
            records.append((match_id, document))
        if max(info["dates"]) < "2024-01-01":
            records.append((None, document))
    if len({match_id for match_id, _ in records if match_id}) != 80:
        raise ValueError("Frozen BBL cohort does not match source")
    phase = estimate_phase_targets([document for match_id, document in records if match_id is None])
    calibrated = RateCalibratedDeliveryModel(model, phase)
    analyses = []
    excluded = []
    partial = Path(str(args.output) + ".partial.json")
    checkpoint_identity = {"source": source_hash.hexdigest(), "model": hashlib.sha256(Path(args.model).read_bytes()).hexdigest(),
                           "evidence": hashlib.sha256(Path(args.evidence).read_bytes()).hexdigest(),
                           "frozen": hashlib.sha256(Path(args.frozen).read_bytes()).hexdigest()}
    if partial.exists():
        saved = json.loads(partial.read_bytes())
        if saved.get("identity") != checkpoint_identity:
            raise ValueError("Partial evidence belongs to a different source/model")
        analyses = saved.get("analyses", [])
        excluded = saved.get("excluded", [])
    resume = bool(analyses or excluded)
    if resume and not args.resume:
        raise ValueError("Partial evidence requires explicit --resume")
    completed = {row["match_id"] for row in analyses} | {row["match_id"] for row in excluded}
    for match_id, document in sorted(((mid, doc) for mid, doc in records if mid), key=lambda item: item[0]):
        info = document["info"]
        if match_id in completed:
            continue
        fixture_date = date.fromisoformat(max(info["dates"]))
        if fixture_date <= date.fromisoformat(model.artifact["as_of"]):
            raise ValueError("Model artifact postdates fixture")
        if fixture_date <= date.fromisoformat(evidence.data["as_of"]):
            raise ValueError("Historical evidence postdates fixture")
        try:
            registry = info["registry"]["people"]
            squads = {team: [registry[name] for name in names] for team, names in info["players"].items()}
            fixture = {"teams": info["teams"], "squads": squads, "toss": info["toss"],
                       "outcome": info.get("outcome", {}), "result": info.get("outcome", {}).get("result")}
            a_ids, b_ids = fixture_parts(fixture)
            a = [{"id": pid, "name": pid} for pid in a_ids]
            b = [{"id": pid, "name": pid} for pid in b_ids]
            aa, aw = attack_for_side(a, b, evidence, model)
            ab, bw = attack_for_side(b, a, evidence, model)
            opportunities = {"A": opportunity_matrix(a, b, evidence, aw, aa),
                             "B": opportunity_matrix(b, a, evidence, bw, ab)}
            from gl_engine.intelligence.population_prior import PopulationColdStart
            from gl_engine.intelligence.population_prior import population_prior
            prior = population_prior()
            if fixture_date <= date.fromisoformat(prior["as_of"]):
                raise ValueError("Population prior postdates fixture")
            cold = PopulationColdStart(calibrated, gender=info.get("gender"), resolved_ids=set(player_ids), prior=prior)
            result = research_match(a, b, delivery_model=cold, bowling_attack_a=aa, bowling_attack_b=ab,
                                    opportunities=opportunities, n_sims=25, seed=42, venue=info.get("venue"))
            for index, trace in enumerate(result["traces"]):
                validate_trajectory(trace, result.get("player_stats", [])[index] if result.get("player_stats") else [], result["player_ids"])
            replay = replay_match(document)
            participants = set(result["player_ids"])
            roles = {pid: "BAT" for pid in participants}
            fantasy = replay_match(document, participation={pid: True for pid in participants}, roles=roles)
            if fantasy["fantasy_points"] is None or set(fantasy["fantasy_points"]) != participants:
                raise ValueError("Incomplete reconstructed fantasy scorecard")
            actual = fantasy["fantasy_points"]
            player_ids = result["player_ids"]
            cold.require_coverage(player_ids, player_ids)
            samples = np.asarray(result["samples"])
            correlation = compare_joint(samples, player_ids)
            picks = player_ids[:11]
            cvc = aligned_captaincy(samples, player_ids, picks, picks[0], picks[1])
            errors = []
            for index, pid in enumerate(player_ids):
                errors.append(float(samples[:, index].mean() - actual[pid]))
            analyses.append({"match_id": match_id, "player_ids": player_ids,
                             "samples": samples.tolist(), "team_totals": result["team_totals"],
                             "wickets": result["wickets"], "actual_wickets": {side: replay["innings"][i]["wickets"] for i, side in enumerate(("A", "B"))},
                             "actual_totals": {side: replay["innings"][i]["runs"] for i, side in enumerate(("A", "B"))},
                             "actual_fantasy": actual, "joint_correlation": correlation.tolist(),
                             "cvc_arithmetic_pass": True, "errors": errors,
                             "role_evidence": "RECONSTRUCTED_BAT_NOT_OFFICIAL_HERO11",
                             "run_out_evidence": "INDIRECT_NOT_VERIFIED",
                             "cold_start": cold.metadata()})
        except (ValueError, RuntimeError) as exc:
            excluded.append({"match_id": match_id, "reason": str(exc)})
        partial.write_text(json.dumps({"identity": checkpoint_identity, "analyses": analyses, "excluded": excluded}, allow_nan=False))
    if not analyses:
        raise ValueError("No eligible full-match BBL analyses")
    errors = np.asarray([error for row in analyses for error in row["errors"]])
    wickets = [row["wickets"][side][i] - row["actual_wickets"][side] for row in analyses for side in ("A", "B") for i in range(25)]
    coverage = [row["actual_fantasy"][pid] >= np.quantile(samples[:, i], .1) and row["actual_fantasy"][pid] <= np.quantile(samples[:, i], .9)
                for row in analyses for samples in (np.asarray(row["samples"]),)
                for i, pid in enumerate(row["player_ids"])]
    report = {"schema_version": "disha.bbl.full-match-validation.v1", "status": "RECONSTRUCTED_RESEARCH_NOT_OFFICIAL_FANTASY_QUALIFIED",
              "cohort": "FROZEN_80_MATCH_DEVELOPMENT", "source_digest": source_hash.hexdigest(),
              "matches": len(analyses), "player_matches": len(errors), "trajectories_per_match": 25,
              "fantasy": {"mae": float(np.abs(errors).mean()), "rmse": float(np.sqrt(np.square(errors).mean())),
                          "p10_p90_coverage": float(np.mean(coverage)),
                          "note": "Small-trajectory quantiles and internal reconstructed targets; not independent platform validation"},
              "wickets": {"simulated_innings": len(wickets), "mae": float(np.abs(wickets).mean()),
                          "rmse": float(np.sqrt(np.square(wickets).mean())), "actual_innings": len(analyses) * 2,
                          "note": "Paired simulated-to-observed wicket distributions; no fitted wicket calibrator"},
              "joint": {"cvc_arithmetic_matches_passed": len(analyses), "correlation_matrices": len(analyses)},
              "official_ground_truth": {"hero11_points": False, "roles": False, "credits": False, "run_out_directness": False},
              "analyses": analyses, "excluded": excluded, "promotion": False}
    raw = json.dumps(report, indent=2, allow_nan=False).encode() + b"\n"
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Evidence is immutable")
    output.write_bytes(raw)
    print(json.dumps({"matches": len(analyses), "excluded": len(excluded), "fantasy": report["fantasy"],
                      "wickets": report["wickets"], "sha256": hashlib.sha256(raw).hexdigest()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "model", "evidence", "frozen", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--resume", action="store_true")
    run(parser.parse_args())
