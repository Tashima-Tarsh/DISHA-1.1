#!/usr/bin/env python3
"""Validate a saved scenario and compose an operational conditional forecast.

No network, AWS write, model retraining, contest entry or payment action.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from gl_engine.intelligence import production_workflow as workflow
from gl_engine.intelligence.bbl_gl_joint import optimize_matchday


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", required=True, type=Path,
                        help="scenario-players.json containing source player evidence")
    parser.add_argument("--report", required=True, type=Path,
                        help="existing ledger-audited matchday report.json")
    parser.add_argument("--samples", required=True, type=Path,
                        help="aligned joint_samples.npy")
    parser.add_argument("--minimum-credits", required=True)
    parser.add_argument("--maximum-credits", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    source = json.loads(args.players.read_text())
    rules_source = f"Caller-supplied IND-SL interval {args.minimum_credits}-{args.maximum_credits}; role/side assumptions explicit"
    rules = {
        "source": rules_source,
        "minimum_credits": args.minimum_credits,
        "maximum_credits": args.maximum_credits,
        "max_per_side": 7,
        "role_limits": {role: [1, 8] for role in workflow.ROLES},
        "captain_multiplier": "2", "vice_multiplier": "1.5",
    }
    players = []
    for row in source["players"]:
        players.append({
            "id": row["id"], "name": row["name"], "side": row["side"],
            "role": row["role"], "credits": row["credits"],
            "eligible": not row["provider"]["withdrawn"],
            "withdrawn": row["provider"]["withdrawn"],
            "evidence_status": row["identity_status"],
            "source": source["source"],
            "model_covered": row["model_batter_covered"] and row["model_bowler_covered"],
        })
    readiness = workflow.evaluate_forecast_input(players=players, rules=rules, final_participants=None)
    report = json.loads(args.report.read_text())
    if (report.get("schema") != "disha.ind-sl.pre-toss-scenario-forecast.v1"
            or report.get("status") != "PRE_TOSS_CONDITIONAL_RESEARCH_FORECAST_NOT_CONFIRMED_XI_OR_RANK_GUARANTEE"
            or report.get("research_only") is False
            or report.get("n_sims_per_variant") is None
            or report.get("audited_innings_per_variant") != 2 * report["n_sims_per_variant"]
            or report.get("fixture", {}).get("format") not in {"T20", "IT20", "ODI"}):
        raise ValueError("Verified pre-toss scenario report with ledger-audited research inputs required")
    samples = np.load(args.samples)
    ids = report["player_ids"]
    roster = {p["id"]: p for p in report["players"]}
    pool = []
    for pid in ids:
        player = next(p for p in players if p["id"] == pid)
        expected_side = "A" if player["side"] == "IND" else "B"
        if expected_side != roster[pid]["side"]:
            raise ValueError("Player source side contradicts scenario roster side")
        pool.append({
            "id": pid, "name": player["name"], "side": roster[pid]["side"],
            "role": player["role"], "credits": player["credits"],
            "ownership": next(row["selection_pct"] for row in source["players"] if row["id"] == pid),
            # Missing current C/VC ownership is explicit; no imputation as observed data.
            "captain_ownership": None, "vice_ownership": None,
            "eligible": player["eligible"],
            "source": source["source"] + "; current C/VC ownership not supplied",
        })
    # Existing engine permits an explicitly incomplete ownership diagnostic only.
    optimizer_rules = {
        "source": rules_source,
        "credit_budget": float(args.maximum_credits),
        "min_credits": float(args.minimum_credits),
        "max_credits": float(args.maximum_credits),
        "max_per_side": rules["max_per_side"],
        "role_limits": rules["role_limits"],
        "captain_multiplier": 2, "vice_multiplier": 1.5,
    }
    normalized_report = {
        **report,
        # This exact status was validated above; do not accept arbitrary report shapes.
        "research_only": True,
        "format": report["fixture"]["format"],
        "n_sims": report["n_sims_per_variant"],
        "audited_innings": report["audited_innings_per_variant"],
    }
    optimized = optimize_matchday(
        normalized_report, samples, {"pool": pool, "rules": optimizer_rules},
        allow_missing_ownership=True,
    )

    candidate = workflow.validate_candidate({
        "player_ids": [p["id"] for p in optimized["players"]],
        "captain_id": optimized["captain"],
        "vice_captain_id": optimized["vice_captain"],
    }, players=players, rules=rules)
    by_id = {p["id"]: p for p in players}
    summaries = []
    quantiles = np.quantile(samples, [.5, .9, .95], axis=0)
    for index, pid in enumerate(ids):
        summaries.append({
            "id": pid, "name": roster[pid]["name"],
            "mean": float(samples[:, index].mean()),
            "p50": float(quantiles[0, index]),
            "p90": float(quantiles[1, index]),
            "p95": float(quantiles[2, index]),
            "evidence_status": by_id[pid]["evidence_status"],
            "model_covered": by_id[pid]["model_covered"],
        })
    selected_ids = set(candidate["player_ids"])
    output = workflow.build_forecast_report(
        readiness=readiness, candidates=[candidate], player_summaries=summaries,
        provenance={
            "model": report.get("model"),
            "scenario": report.get("scenario"),
            "n_sims": report.get("n_sims_per_variant"),
            "audited_innings": report.get("audited_innings_per_variant"),
            "scenario_partition": optimized["scenario_blocks"],
            "selection_objective": optimized["objective"],
            "current_cvc_ownership_observed": False,
            "omitted_player_ids": sorted(set(readiness["eligible_player_ids"]) - selected_ids),
            "scenario_omitted_player_ids": sorted(set(ids) - selected_ids),
            "omission_scope": "All eligible squad players; scenario_omitted_player_ids is restricted to this 22-player hypothetical XI",
            "rules": rules,
            "rules_source": rules_source,
            "source_revision": report.get("source_revision") or report.get("code_revision"),
            "workflow_revision": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True,
                cwd=Path(__file__).resolve().parents[1],
            ).strip(),
            "input_sha256": {
                "players": hashlib.sha256(args.players.read_bytes()).hexdigest(),
                "report": hashlib.sha256(args.report.read_bytes()).hexdigest(),
                "samples": hashlib.sha256(args.samples.read_bytes()).hexdigest(),
                "rules": hashlib.sha256(json.dumps(rules, sort_keys=True, default=str).encode()).hexdigest(),
            },
            "optimizer_status": optimized["status"],
        },
    )
    output["optimizer_diagnostics"] = {
        "credits": optimized["credits"],
        "audit_mean": optimized["audit_mean"],
        "audit_quantiles": optimized["audit_quantiles"],
        "feasible_xis_by_credits": optimized["feasible_xis_by_credits"],
        "ordered_pairs_screened": optimized["ordered_pairs_screened"],
        "shortlisted_pairs": optimized["shortlisted_pairs"],
        "constraints_verified": optimized["constraints_verified"],
        "guaranteed_unique": optimized["guaranteed_unique"],
        "rank_probability": optimized["rank_probability"],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise ValueError("Refuse to overwrite an existing forecast artifact")
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "status": output["forecast_status"],
        "engine_status": output["engine_status"],
        "credits": candidate["credits"],
        "captain": candidate["captain_id"],
        "vice_captain": candidate["vice_captain_id"],
        "cold_start_ids": output["cold_start_ids"],
        "actual_contest_rank_calibrated": False,
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
