"""Bounded, checksummed BBL retrospective replay and frozen-shrinkage evaluation.

This is not a prospective pre-lock forecast. Target-match scorecards supply only
the labelled playing XI/toss and the separately reconstructed evaluation target.
No target-match delivery is used as a model feature. Unsupported roster/event
records are excluded rather than silently repaired.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from gl_engine.intelligence.bbl_replacement_replay import observed_rosters, simulation_playing_xi
from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import load_evidence
from gl_engine.intelligence.fantasy_shrinkage import load_shrinkage
from gl_engine.intelligence.full_match_research import evaluate_fixture, source_document
from gl_engine.intelligence.population_prior import PopulationColdStart, population_prior
from gl_engine.historical_replay import replay_match
from gl_engine.official_scoring import RULE_VERSION
from scripts.audit_bbl_joint_backtest import xi_weights
from scripts.run_chronological_full_match_pilot import digest


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def archive_digest(path: Path) -> str:
    """Stream the source archive's uncompressed-data digest."""
    h = hashlib.sha256()
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            with archive.open(name) as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    h.update(chunk)
    return h.hexdigest()


def metrics(rows: list[dict], method: str) -> dict:
    if not rows:
        raise ValueError("No matched player evaluations")
    errors = np.asarray([row[method] - row["actual"] for row in rows], dtype=float)
    actual = np.asarray([row["actual"] for row in rows], dtype=float)
    prediction = np.asarray([row[method] for row in rows], dtype=float)
    top_actual = set(np.argsort(-actual, kind="stable")[:min(5, len(rows))])
    top_predicted = set(np.argsort(-prediction, kind="stable")[:min(5, len(rows))])
    return {
        "players": len(rows),
        "mae": float(np.abs(errors).mean()),
        "rmse": float(np.sqrt(np.square(errors).mean())),
        "bias": float(errors.mean()),
        "actual_ge_100": int((actual >= 100).sum()),
        "actual_ge_100_predicted_ge_100": int(((actual >= 100) & (prediction >= 100)).sum()),
        "actual_ge_100_recall": float(((actual >= 100) & (prediction >= 100)).sum() / max(1, (actual >= 100).sum())),
        "pooled_top5_actual_recall": len(top_actual & top_predicted) / len(top_actual),
        "mean_absolute_gain_vs_global_mean": float(np.abs(actual - actual.mean()).mean() - np.abs(errors).mean()),
    }


def lineup_metrics(rows: list[dict], method: str) -> dict:
    ids = [row["player_id"] for row in rows]
    actual = np.asarray([row["actual"] for row in rows], dtype=float)
    predicted = np.asarray([row[method] for row in rows], dtype=float)
    weights = xi_weights(predicted)
    selected = [pid for pid, weight in zip(ids, weights) if weight > 0]
    captain = ids[int(np.argmax(weights))]
    vice = ids[int(np.flatnonzero(weights == 1.5)[0])]
    return {
        "selected_ids": selected,
        "captain": captain,
        "vice_captain": vice,
        "actual_xi_points": float(actual @ weights),
        "heuristic_captain_is_actual_top_scorer": captain == ids[int(np.argmax(actual))],
        "heuristic_vice_is_actual_top2_scorer": vice in [ids[i] for i in np.argsort(-actual)[:2]],
        "selection_note": "Top-11 heuristic without platform roles, credits, opponent lineup, contest or ownership constraints; not a valid GL team.",
    }


def summarize_match(row: dict) -> dict:
    result = {
        "match_id": row["match_id"],
        "date": row["date"],
        "source_sha256": row["source_sha256"],
        "seed": row["seed"],
        "playing_xi": row["playing_xi"],
        "roster": row["roster"],
        "population_fallback": row["population_fallback"],
        "raw": metrics(row["players"], "raw"),
        "shrinkage": metrics(row["players"], "shrinkage"),
        "raw_selection": lineup_metrics(row["players"], "raw"),
        "shrinkage_selection": lineup_metrics(row["players"], "shrinkage"),
        "player_rows": row["players"],
    }
    return result


def run(args) -> dict:
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Evidence output is immutable")
    protocol_path = Path(args.protocol)
    protocol = json.loads(protocol_path.read_bytes())
    if protocol.get("schema") != "disha.bbl.retrospective-replay.protocol.v1":
        raise ValueError("Unsupported replay protocol")
    if protocol.get("prospective_prelock") is not False or protocol.get("promotion") is not False:
        raise ValueError("Retrospective research protocol must forbid prospective/promotion claims")
    if protocol.get("sims") != 50 or protocol.get("seed_policy") != "fixture_date_yyyymmdd":
        raise ValueError("Frozen 50-simulation date-seed protocol required")
    model_path = Path(args.model)
    evidence_path = Path(args.evidence)
    shrinkage_path = Path(args.shrinkage)
    for key, path in (("model_sha256", model_path), ("evidence_sha256", evidence_path), ("shrinkage_sha256", shrinkage_path)):
        if protocol["artifacts"][key] != digest(path):
            raise ValueError("Protocol artifact mismatch: " + key)
    archive = Path(args.archive)
    if protocol["artifacts"]["archive_sha256"] != archive_digest(archive):
        raise ValueError("Protocol Cricsheet archive mismatch")
    model = load_model(model_path)
    evidence = load_evidence(evidence_path)
    shrinkage = load_shrinkage(shrinkage_path, expected_sha256=protocol["artifacts"]["shrinkage_sha256"])
    if protocol["cutoffs"]["model_as_of"] != model.artifact.get("as_of") or protocol["cutoffs"]["evidence_as_of"] != evidence.data.get("as_of"):
        raise ValueError("Model/evidence cutoff binding mismatch")
    prior = population_prior()
    if protocol["cutoffs"]["population_prior_as_of"] != prior["as_of"]:
        raise ValueError("Population prior binding mismatch")
    checkpoint = output.with_suffix(output.suffix + ".partial.json")
    identity = {"protocol_sha256": digest(protocol_path), "protocol_canonical_sha256": hashlib.sha256(canonical(protocol)).hexdigest()}
    matches, excluded = [], []
    if checkpoint.exists():
        if not args.resume:
            raise ValueError("Existing checkpoint requires explicit --resume")
        saved = json.loads(checkpoint.read_bytes())
        if saved.get("identity") != identity:
            raise ValueError("Checkpoint protocol mismatch")
        matches, excluded = saved["matches"], saved["excluded"]
    completed = {row["match_id"] for row in matches} | {row["match_id"] for row in excluded}
    seen = set()
    for requested in protocol["fixtures"]:
        mid = requested["match_id"]
        if mid in seen or mid in completed:
            continue
        seen.add(mid)
        with zipfile.ZipFile(archive) as source_archive:
            raw = source_archive.read(mid + ".json")
        source_hash = hashlib.sha256(raw).hexdigest()
        if requested["source_sha256"] != source_hash:
            raise ValueError("Fixture source mismatch: " + mid)
        document = source_document(archive, mid)
        fixture_date = date.fromisoformat(max(document["info"]["dates"]))
        if requested["date"] != fixture_date.isoformat():
            raise ValueError("Fixture date mismatch: " + mid)
        if any(fixture_date <= date.fromisoformat(value) for value in (model.artifact["as_of"], evidence.data["as_of"], prior["as_of"], shrinkage["cutoff"])):
            excluded.append({"match_id": mid, "reason": "chronology_gate_failed", "source_sha256": source_hash})
            continue
        try:
            roster = observed_rosters(document)
            playing_xi = simulation_playing_xi(document)
            participants = list(document["info"]["registry"]["people"].values())
            actual = replay_match(document, participation={pid: True for pid in participants}, roles={pid: "BAT" for pid in participants})
            if actual["fantasy_scoring_status"] != "RECONSTRUCTED_CURRENT_PROFILE_NOT_PLATFORM_GROUND_TRUTH":
                raise ValueError("Reconstructed scoring unavailable: " + str(actual["unsupported_events"]))
            if set(actual["fantasy_points"]) != set(participants):
                raise ValueError("Incomplete observed participant scorecard")
            active_ids = [pid for ids in playing_xi.values() for pid in ids]
            if len(active_ids) != 22 or len(set(active_ids)) != 22 or not set(active_ids) <= set(participants):
                raise ValueError("Unsupported retrospective playing XI")
            if not set(active_ids) <= set(actual["fantasy_points"]):
                raise ValueError("Active XI missing reconstructed points")
            active = PopulationColdStart(model, gender="male", resolved_ids=set(participants), prior=prior)
            result = evaluate_fixture(document, model=active, identity_evidence=evidence,
                                      n_sims=50, seed=int(fixture_date.strftime("%Y%m%d")),
                                      playing_xi=playing_xi, include_samples=True)
            prediction = result["prediction"]
            if set(prediction["players"]) != set(active_ids) or set(prediction["player_ids"]) != set(active_ids):
                raise ValueError("Prediction and active XI mismatch")
            samples = np.asarray(prediction["joint_samples"], dtype=float)
            from scripts.evaluate_bbl_fantasy_shrinkage import estimate
            blended, medians = estimate(samples, prediction["player_ids"], shrinkage["players"], shrinkage["population"])
            if not np.isfinite(blended).all() or not np.isfinite(medians).all():
                raise ValueError("Non-finite shrinkage estimate")
            players = []
            for pid in prediction["player_ids"]:
                stats = prediction["players"][pid]
                players.append({"player_id": pid, "side": stats["side"],
                                "raw": stats["mean"], "shrinkage": blended[prediction["player_ids"].index(pid)],
                                "actual": actual["fantasy_points"][pid], "raw_quantiles": stats["quantiles"]})
            matches.append(summarize_match({"match_id": mid, "date": fixture_date.isoformat(),
                "source_sha256": source_hash, "seed": prediction["seed"], "playing_xi": playing_xi,
                "roster": roster, "population_fallback": active.metadata(), "players": players}))
        except (ValueError, RuntimeError, KeyError, TypeError) as exc:
            excluded.append({"match_id": mid, "reason": str(exc), "source_sha256": source_hash})
        checkpoint.write_text(json.dumps({"identity": identity, "matches": matches, "excluded": excluded}, indent=2, allow_nan=False) + "\n")
        print(json.dumps({"match_id": mid, "completed": len(matches), "excluded": len(excluded)}), flush=True)
    all_players = [{**row, "match_id": match["match_id"]} for match in matches for row in match["player_rows"]]
    report = {
        "schema": "disha.bbl.retrospective-replay.evaluation.v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "RETROSPECTIVE_RECONSTRUCTED_RESEARCH_NOT_INDEPENDENT_NOT_PLATFORM_QUALIFIED",
        "protocol": protocol,
        "protocol_sha256": digest(protocol_path),
        "source_revision": args.source_revision,
        "matches": matches,
        "excluded": excluded,
        "aggregate": {
            "matches": len(matches),
            "players": len(all_players),
            "raw": metrics(all_players, "raw"),
            "shrinkage": metrics(all_players, "shrinkage"),
        },
        "point_scope": "ALL_BAT_RECONSTRUCTION_INDIRECT_RUN_OUT_APPROXIMATION_NOT_PLATFORM_TRUTH",
        "rule_version": RULE_VERSION,
        "limitations": [
            "Retrospective source-derived XI/toss is not a true pre-lock forecast or original archived inference reproduction.",
            "Only target fixtures with supported replacement roster and event reconstruction are included; excluded records remain visible.",
            "Player means use 50 trajectories; small-sample Monte Carlo uncertainty and fixture-level dependence remain.",
            "Selection heuristic lacks platform roles, credits, ownership, opponent lineups and contest constraints; no Rank 1-10 or top-percentile claim.",
            "Frozen shrinkage is a development candidate, not a production model or universal repair.",
        ],
        "model_promotion": False,
        "full_fantasy_calibrated": False,
        "prospective_rank_certified": False,
    }
    raw = json.dumps(report, indent=2, allow_nan=False).encode() + b"\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    print(json.dumps({"output": str(output), "sha256": hashlib.sha256(raw).hexdigest(),
                      "aggregate": report["aggregate"], "excluded": excluded}, indent=2), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protocol", "archive", "model", "evidence", "shrinkage", "output", "source-revision"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--resume", action="store_true")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
