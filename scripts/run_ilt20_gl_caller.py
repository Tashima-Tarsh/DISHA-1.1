"""Run one caller-attested ILT20 Grand League research fixture.

Requires explicit XI/toss/venue and platform evidence. No live-data discovery,
fabricated coefficients, or contest-rank claims. Publishes only via caller.
"""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import HistoricalEvidence
from gl_engine.intelligence.ilt20_fielding import build_models, fit_ilt20_fielding
from gl_engine.intelligence.ilt20_gl import prediction_document, validate_fixture
from gl_engine.intelligence.lineup_research import optimize
from gl_engine.intelligence.pipeline import research_match
from gl_engine.intelligence.population_prior import PopulationColdStart


def execute(args):
    fixture = json.loads(Path(args.fixture).read_bytes())
    validated = validate_fixture(fixture)
    model = load_model(args.model)
    evidence = HistoricalEvidence(json.loads(Path(args.evidence).read_bytes()))
    if model.match_format != "T20" or model.artifact["gender"] != "male":
        raise ValueError("ILT20 male T20 model required")
    evidence.require_prior(date.fromisoformat(fixture["match_date"]))
    archive_mismatch = model.artifact.get("archive_sha256") != evidence.data["archive_sha256"]
    if archive_mismatch and not args.allow_archive_mismatch_research:
        raise ValueError("Model and evidence archive mismatch; explicit research-only override required")
    order = ["A", "B"] if validated["batting_first"] == "A" else ["B", "A"]
    sides = [[row for row in validated["players"] if row["side"] == side] for side in order]
    resolved = {row["id"] for row in validated["players"]}
    delivery = PopulationColdStart(model, gender="male", resolved_ids=resolved)
    delivery.require_coverage([row["id"] for row in validated["players"]],
                              [row["id"] for side in sides for row in side])
    opportunities = {}
    attacks = []
    for side, rows in zip(("A", "B"), sides):
        ids = [row["id"] for row in rows]
        logits, weights = evidence.opportunities(ids, ids, all_observed_innings=False)
        original_side = next(label for label in ("A", "B")
                             if {row["id"] for row in fixture["playing_xi"][label]} == {row["id"] for row in rows})
        known = [ids.index(pid) for pid in fixture["bowling_attacks"][original_side]]
        attack = [rows[i] for i in known]
        attacks.append(attack)
        opportunities[side] = {"batting_logits": logits, "bowling_weights": weights[known].tolist(),
                               "bowler_ids": [row["id"] for row in attack]}
    fielding_evidence = fit_ilt20_fielding(args.archive, before=fixture["match_date"])
    dismissal, fielding, fielding_meta = build_models(fielding_evidence, rng=np.random.default_rng(args.seed + 17))
    keeper_a = next(row["id"] for row in sides[0] if row.get("wicketkeeper"))
    keeper_b = next(row["id"] for row in sides[1] if row.get("wicketkeeper"))
    result = research_match(*sides, delivery_model=delivery, bowling_attack_a=attacks[0], bowling_attack_b=attacks[1],
                            opportunities=opportunities, n_sims=args.simulations, seed=args.seed,
                            venue=fixture["venue"], dismissal_model=dismissal, fielding_model=fielding,
                            wicketkeeper=keeper_a, wicketkeeper_b=keeper_b,
                            fielding_xi_a=[row["id"] for row in sides[0]], fielding_xi_b=[row["id"] for row in sides[1]])
    ids = result["player_ids"]
    samples = np.asarray(result["samples"])
    if samples.shape != (args.simulations, 22) or not np.isfinite(samples).all():
        raise ValueError("Invalid joint ILT20 player scenarios")
    analysis = {"research_only": True, "analysis_id": fixture["match_id"], "player_ids": ids,
                "n_sims": args.simulations,
                "players": [{"id": pid, "name": next(row["name"] for row in validated["players"] if row["id"] == pid),
                             "side": "A" if pid in {row["id"] for row in sides[0]} else "B", "mean": float(samples[:, i].mean()), "variance": float(samples[:, i].var(ddof=1)),
                             "quantiles": np.quantile(samples[:, i], [.1, .5, .9]).tolist()} for i, pid in enumerate(ids)],
                "covariance": result["covariance"].tolist()}
    optimizer_pool = [{key: row[key] for key in ("id", "role", "credits", "ownership", "side", "source")}
                      for row in validated["players"]]
    for row in optimizer_pool:
        row["side"] = "A" if row["id"] in {p["id"] for p in sides[0]} else "B"
    gl = optimize(analysis, optimizer_pool, fixture["contest_rules"], "GL", args.ownership_weight)
    selected = [row["id"] for row in gl["players"]]
    captain = next(row["id"] for row in gl["players"] if row["captain"])
    vice = next(row["id"] for row in gl["players"] if row["vice_captain"])
    from gl_engine.intelligence.bbl_st_as_evidence import aligned_captaincy
    arithmetic = aligned_captaincy(samples, ids, selected, captain, vice,
                                   captain_multiplier=fixture["contest_rules"]["captain_multiplier"],
                                   vice_multiplier=fixture["contest_rules"]["vice_multiplier"])
    gl["joint_validation"] = {"scenarios": args.simulations, "mean": float(arithmetic["team_scores"].mean()),
                              "p10": float(np.quantile(arithmetic["team_scores"], .1)),
                              "p90": float(np.quantile(arithmetic["team_scores"], .9)), "arithmetic_recomputed": True}
    report = {"schema_version": "disha.ilt20.gl.execution.v1", "status": "CONDITIONAL_GL_RESEARCH_NOT_RANK_CERTIFIED",
**prediction_document(fixture, created_at=fixture.get("forecast_recorded_at")), "fixture": fixture,
              "forecast_recorded_at_evidence": fixture.get("forecast_recorded_at", "CURRENT_TIME"),
              "historical_replay": fixture.get("historical_replay", False),
              "model_archive_sha256": model.artifact.get("archive_sha256"),
              "evidence_archive_sha256": evidence.data["archive_sha256"],
              "archive_scope_match": not archive_mismatch,
              "archive_mismatch_research_override": archive_mismatch,
              "model_sha256": hashlib.sha256(Path(args.model).read_bytes()).hexdigest(),
              "evidence_sha256": hashlib.sha256(Path(args.evidence).read_bytes()).hexdigest(),
              "source_fielding": {key: value for key, value in fielding_meta.items()},
              "coverage": delivery.metadata(), "actual_trajectories": len(result["traces"]),
              "legal_deliveries": sum(trace["legal_balls"] for pair in result["traces"] for trace in pair),
              "player_ids": ids, "players": analysis["players"], "joint_samples": samples.tolist(),
              "gl": gl, "fielding_credit_present": any(player.get("catches", 0) or player.get("stumpings", 0) or player.get("run_outs_direct", 0) or player.get("run_outs_indirect", 0)
                                                       for simulation in (result.get("player_stats") or []) for player in simulation.values()),
              "contest_rank_predictions_enabled": False, "rank_1_guaranteed": False, "promotion": False}
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("ILT20 GL evidence is immutable")
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if args.s3_bucket and args.s3_prefix:
        import boto3
        bucket = args.s3_bucket
        prefix = args.s3_prefix.rstrip("/")
        s3 = boto3.Session(region_name="ap-southeast-2").client("s3")
        artifacts = {"result.json": output.read_bytes(),
                     "fixture.json": Path(args.fixture).read_bytes(),
                     "gl-team.json": json.dumps(gl, indent=2, allow_nan=False).encode() + b"\n"}
        versions = {}
        for name, content in artifacts.items():
            response = s3.put_object(Bucket=bucket, Key=prefix + "/" + name, Body=content,
                                     ExpectedBucketOwner="602322433189", ContentType="application/json",
                                     ServerSideEncryption="AES256", IfNoneMatch="*",
                                     Metadata={"project": "DISHA-1.1", "scope": "ILT20", "status": "RESEARCH"})
            versions[name] = {"version": response.get("VersionId"), "sha256": hashlib.sha256(content).hexdigest(),
                              "size": len(content)}
        report["s3_artifacts"] = versions
        report["manifest_published"] = False
        manifest = {**report, "manifest_published": True}
        response = s3.put_object(Bucket=bucket, Key=prefix + "/manifest.json",
                                 Body=json.dumps(manifest, indent=2, allow_nan=False).encode() + b"\n",
                                 ExpectedBucketOwner="602322433189", ContentType="application/json",
                                 ServerSideEncryption="AES256", IfNoneMatch="*",
                                 Metadata={"project": "DISHA-1.1", "scope": "ILT20", "status": "RESEARCH"})
        print(json.dumps({"manifest_version": response.get("VersionId"), "artifacts": versions}))
    print(json.dumps({"status": report["status"], "forecast_id": report["forecast_id"],
                      "actual_trajectories": report["actual_trajectories"], "credits": gl["credits"],
                      "gl": gl["players"], "joint": gl["joint_validation"],
                      "fielding_credit_present": report["fielding_credit_present"],
                      "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fixture", "model", "evidence", "archive", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--simulations", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ownership-weight", type=float, default=0.1)
    parser.add_argument("--s3-bucket")
    parser.add_argument("--s3-prefix")
    parser.add_argument("--allow-archive-mismatch-research", action="store_true")
    args = parser.parse_args()
    if not 2 <= args.simulations <= 1000:
        raise ValueError("ILT20 research permits 2-1000 scenarios")
    if bool(args.s3_bucket) != bool(args.s3_prefix):
        raise ValueError("Both S3 bucket and prefix required for immutable publication")
    execute(args)
