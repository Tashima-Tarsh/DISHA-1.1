"""Caller-supplied ST/AS XI and toss: conditional BBL research execution.

Not a confirmed-platform XI or a guaranteed contest ranking. Unknown numeric
opportunity evidence is zero; unseen player skill is an explicit population
fallback, never a fabricated coefficient or a zero-skill assertion.
"""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path

import numpy as np

from gl_engine.intelligence.bbl_st_as_evidence import aligned_captaincy
from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import HistoricalEvidence
from gl_engine.intelligence.full_match_calibration import RateCalibratedDeliveryModel, estimate_phase_targets
from gl_engine.intelligence.lineup_research import optimize
from gl_engine.intelligence.pipeline import research_match
from gl_engine.intelligence.population_prior import PopulationColdStart

XI = {
    "Adelaide Strikers": [
        ("Matthew Short", "a90e53ec"), ("Ben Stokes", "e087956b"),
        ("Mackenzie Harvey", "47dc9794"), ("Liam Scott", "0ebb3444"),
        ("Mark Chapman", "7fa12533"), ("Jason Sangha", "8e3cb0e9"),
        ("Jerrssis Wadia", "6ef38020"), ("Lachlan Bangs", "espncricinfo:1295054"),
        ("Henry Thornton", "055be93a"), ("Haris Rauf", "24bb1c2f"),
        ("Lloyd Pope", "616a8149"), ("Harry Nielsen", "0ea1455a"),
    ],
    "Sydney Thunder": [
        ("David Warner", "dcce6f09"), ("Sam Konstas", "3c34c9e1"),
        ("Cameron Bancroft", "399b0b94"), ("Sam Billings", "c16d4035"),
        ("Matthew Gilkes", "d85b0f8b"), ("Nic Maddinson", "44afbf2d"),
        ("Daniel Sams", "caf69bf7"), ("Chris Green", "19b9f399"),
        ("Trent Boult", "a818c1be"), ("Lockie Ferguson", "2f9d0389"),
        ("Tanveer Sangha", "52c952d9"), ("Hugo Burdon", "309e9b1c"),
    ],
}


def execute(args):
    hero = json.loads(Path(args.hero11).read_bytes())
    pool = {row["name"]: row for row in hero["players"]}
    if len(pool) != 37:
        raise ValueError("Expected preserved 37-player HERO11 pool")
    raw = []
    for team, players in XI.items():
        if len(players) != 12 or len({pid for _, pid in players}) != 12:
            raise ValueError("Eleven active players plus one designated fielder per side required")
        for name, pid in players:
            if name not in pool:
                raise ValueError("Missing HERO11 observation: " + name)
            row = pool[name]
            raw.append({"id": pid, "name": name, "side": team, "role": row["platform_role"],
                        "credits": row["displayed_credits"], "ownership": row["selection_pct"],
                        "source": "USER_SCREENSHOT_HERO11_AND_CALLER_SUPPLIED_XI_TOSS"})
    if len({row["id"] for row in raw}) != 24:
        raise ValueError("Caller-supplied XI must have 24 distinct identities including designated substitutes")
    batting_first = "Adelaide Strikers"
    teams = [batting_first, next(team for team in XI if team != batting_first)]
    active = {team: [row for row in raw if row["side"] == team] for team in teams}
    # The two designated fielders are retained in the pool but not active XI.
    designated_fielders = {"Hugo Burdon", "Harry Nielsen"}
    for team in teams:
        active[team] = [row for row in active[team] if row["name"] not in designated_fielders]
        if len(active[team]) != 11:
            raise ValueError("Caller supplied designated-fielder substitution must leave eleven active players")
    model = load_model(args.model)
    evidence = HistoricalEvidence(json.loads(Path(args.evidence).read_bytes()))
    evidence.require_prior(date(2026, 12, 16))
    # Preserve original phase calibration; do not fit anything on this fixture.
    from run_bbl_scientific_qualification import documents
    phase = estimate_phase_targets([document for _, document, _ in documents(args.archive)
                                    if max(document["info"]["dates"]) < "2024-01-01"])
    incumbent = RateCalibratedDeliveryModel(model, phase)
    sides = [[{"id": row["id"], "name": row["name"], "role": row["role"]} for row in active[team]] for team in teams]
    # BBL archive evidence predates several caller-supplied XIs. A zero workload
    # is evidence missing, not zero player ability. Population fallback is explicit.
    resolved = {row["id"] for side in sides for row in side}
    fallback = PopulationColdStart(incumbent, gender="male", resolved_ids=resolved)
    fallback.require_coverage([row["id"] for side in sides for row in side],
                              [row["id"] for side in sides for row in side])
    opportunities = {}
    attacks = []
    for index, side in enumerate(sides):
        ids = [row["id"] for row in side]
        # Unknown position counts receive the existing neutral smoothing. Missing
        # bowling history remains zero and is not used as observed workload.
        logits, weights = evidence.opportunities(ids, ids, all_observed_innings=False)
        known = [i for i, weight in enumerate(weights) if weight > 0]
        if len(known) < 5:
            raise ValueError("Insufficient observed bowling workload; no invented five-bowler attack")
        attack = [side[i] for i in known]
        attacks.append(attack)
        opportunities["AB"[index]] = {"batting_logits": logits, "bowling_weights": weights[known].tolist(),
                                     "bowler_ids": [row["id"] for row in attack]}
    result = research_match(*sides, delivery_model=fallback, bowling_attack_a=attacks[0], bowling_attack_b=attacks[1],
                            opportunities=opportunities, n_sims=args.simulations, seed=args.seed,
                            venue=args.venue)
    ids = result["player_ids"]
    samples = np.asarray(result["samples"])
    if not np.isfinite(samples).all() or samples.shape != (args.simulations, 22):
        raise ValueError("Invalid joint player scenarios")
    report = {"research_only": True, "player_ids": ids, "analysis_id": "st-as-caller-xi-20261216-v1",
              "n_sims": args.simulations,
              "players": [{"id": pid, "name": next(row["name"] for row in raw if row["id"] == pid),
                           "side": "A" if pid in {row["id"] for row in sides[0]} else "B",
                           "mean": float(samples[:, i].mean()), "variance": float(samples[:, i].var(ddof=1)),
                           "quantiles": np.quantile(samples[:, i], [.1, .5, .9]).tolist()} for i, pid in enumerate(ids)],
              "covariance": result["covariance"].tolist()}
    pool_by_side = {"A": sides[0], "B": sides[1]}
    # Only active-XI players are available to the optimizer; no invented reserve
    # credit, role, or replacement eligibility is introduced.
    optimizer_pool = [{"id": row["id"], "role": row["role"], "credits": row["credits"],
                       "ownership": row["ownership"], "side": side, "source": row["source"]}
                      for side, rows in pool_by_side.items() for row in raw
                      if row["id"] in {p["id"] for p in rows}]
    rules = {"credit_budget": 100, "max_per_side": 11,
             "role_limits": {"WK": [1, 4], "BAT": [1, 6], "AR": [1, 4], "BOWL": [1, 4]},
             "captain_multiplier": 2, "vice_multiplier": 1.5,
             "source": "EXPLICIT_RESEARCH_CONSTRAINTS_NOT_VERIFIED_HERO11_RULES"}
    teams_out = {}
    for mode, ownership_weight in (("GL", 0.1), ("SL", 0.0)):
        team = optimize(report, optimizer_pool, rules, mode, ownership_weight)
        selected = [row["id"] for row in team["players"]]
        captain = next(row["id"] for row in team["players"] if row["captain"])
        vice = next(row["id"] for row in team["players"] if row["vice_captain"])
        joint = aligned_captaincy(samples, ids, selected, captain, vice)
        team["joint_validation"] = {"simulations": int(samples.shape[0]),
                                    "mean_team_score": float(joint["team_scores"].mean()),
                                    "p10": float(np.quantile(joint["team_scores"], .1)),
                                    "p90": float(np.quantile(joint["team_scores"], .9)),
                                    "arithmetic_recomputed": True}
        teams_out[mode] = team
    evidence_out = {"schema_version": "disha.bbl.st-as.caller-xi-research.v1",
                    "status": "CONDITIONAL_RESEARCH_NOT_RANK_CERTIFIED",
                    "fixture": {"teams": teams, "toss": {"winner": "Sydney Thunder", "decision": "field"},
                                "batting_first": batting_first, "venue": args.venue,
                                "xi_evidence": "CALLER_SUPPLIED_NOT_INDEPENDENTLY_CONFIRMED",
                                "designated_fielders": sorted(designated_fielders)},
                    "unknown_policy": "UNKNOWN_NUMERIC_OPPORTUNITY_ZERO_NO_ZERO_SKILL_OR_FABRICATED_COEFFICIENTS",
                    "canonical_identity": {"Lachlan Bangs": "espncricinfo:1295054", "cricsheet_id": None,
                                           "status": "PROVIDER_ID_VERIFIED_CRICSHEET_ID_UNRESOLVED"},
                    "coverage": fallback.metadata(),
                    "n_sims": args.simulations, "seed": args.seed,
                    "actual_trajectories": len(result["traces"]),
                    "legal_deliveries": sum(t["legal_balls"] for pair in result["traces"] for t in pair),
                    "player_ids": ids, "players": report["players"], "teams": teams_out,
                    "contest_rank_predictions_enabled": False, "rank_1_guaranteed": False,
                    "fielding_modeled": False, "scoring_profile_hero11_equivalence": "USER_REPORTED_NOT_INDEPENDENTLY_VERIFIED",
                    "promotion": False}
    raw_out = json.dumps(evidence_out, indent=2, allow_nan=False).encode() + b"\n"
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Evidence output immutable")
    output.write_bytes(raw_out)
    print(json.dumps({"status": evidence_out["status"], "simulations": args.simulations,
                      "coverage": evidence_out["coverage"],
                      "teams": {mode: {"players": team["players"], "credits": team["credits"],
                                       "joint": team["joint_validation"]} for mode, team in teams_out.items()},
                      "sha256": hashlib.sha256(raw_out).hexdigest()}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "evidence", "archive", "hero11", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--simulations", type=int, default=1000)
    parser.add_argument("--venue", default="Manuka Oval, Canberra")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if not 2 <= args.simulations <= 1000:
        raise ValueError("Conditional caller-XI research permits 2-1000 scenarios")
    execute(args)
