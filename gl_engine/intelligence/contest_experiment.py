"""Offline exploratory contest experiment. Never writes to the official forecast store."""
import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

import numpy as np

from ..ball_simulator import BallByBallGenerativeSimulator
from ..platform_scoring import profile
from .bbl_gl_joint import optimize_joint
from .delivery import load_model
from .player_styles import apply_styles
from .population_prior import PopulationColdStart


def run(request, model):
    if request["field"].get("hero11_match_date",request["date"]) != request["date"]:
        raise ValueError("Hero11 date must match fixture")
    players = request["pool"]
    ids = [p["id"] for p in players]
    if len(ids) != 22 or len(set(ids)) != 22 or any(p["eligible"] is not True for p in players):
        raise ValueError("Provide exactly two distinct scenario XIs")
    if model.match_format != "T20" or date.fromisoformat(model.artifact["as_of"]) >= date.fromisoformat(request["date"]):
        raise ValueError("Use a T20 artifact predating the match")
    if request["gender"] != model.artifact["gender"]:
        raise ValueError("Model cohort mismatch")
    sides = {s: apply_styles([p.copy() for p in players if p["side"] == s]) for s in "AB"}
    attacks = {}
    for side, squad in sides.items():
        by_id = {p["id"]: p for p in squad}
        attack = request["attacks"][side]
        if len(squad) != 11 or len(set(attack)) != len(attack) or not 5 <= len(attack) <= 11 or not set(attack) <= by_id.keys():
            raise ValueError("Invalid batting order or bowling attack")
        attacks[side] = [by_id[i] for i in attack]
    bowlers = [p["id"] for group in attacks.values() for p in group]
    missing = {"batters": [i for i in ids if "batter="+i not in model.index],
               "bowlers": [i for i in bowlers if "bowler="+i not in model.index]}
    active = model
    if any(missing.values()) and request.get("allow_population_prior") is True:
        resolved = set(request["resolved_ids"])
        if set(ids) != resolved:
            raise ValueError("Provide registry-resolved player IDs")
        active = PopulationColdStart(model, gender=request["gender"], resolved_ids=resolved)
        if active.prior["as_of"][:10] >= request["date"]:
            raise ValueError("Fallback prior must predate fixture")
    active.require_coverage(ids, bowlers)
    seed, count = request["seed"], request["simulations"]
    if type(count) is not int or not 24 <= count <= 10000:
        raise ValueError("Use 24 to 10000 simulations")
    sim = BallByBallGenerativeSimulator(seed=seed, delivery_model=active, venue=request["venue"])
    outcome = sim.simulate_match_samples(
        sides["A"], sides["B"], n_sims=count, bowling_attack_a=attacks["A"],
        bowling_attack_b=attacks["B"], opportunities=request.get("opportunities"),
        ledger_sink=lambda record: None)
    options = dict(request["portfolio"])
    if "venue_sensitivity" in options:
        raise ValueError("Venue weights must come from the simulated innings")
    if "venue_history" in request:
        history = request["venue_history"]
        if history["venue"] != request["venue"] or date.fromisoformat(history["through"]) >= date.fromisoformat(request["date"]):
            raise ValueError("Require earlier scores at the same venue")
        k = count // 3
        totals = outcome["team_totals"]["A"]
        options["venue_sensitivity"] = dict(source=history["source"], history=history["runs"],
                                             selection=totals[k:2*k], audit=totals[2*k:])
    report = optimize_joint(
        outcome["samples"], outcome["player_ids"], players, request["rules"],
        credit_policy="EXPLICIT", shortlist=request.get("shortlist", 400),
        contest_simulation=request["field"], compare_portfolio=options,
        allow_missing_ownership=request["field"].get("allow_missing_ownership", False))
    report.update(
        match_id=request["match_id"], source=request["source"], lock_ready=False,
        cricket_seed=seed, model_as_of=model.artifact["as_of"], player_names={p["id"]: p["name"] for p in players},
        coverage=outcome["coverage"], platform=profile(request["platform"]),
        fallback=missing, audited_matches=outcome["delivery_ledgers_audited"],
        venue_feature_present=("venue="+request["venue"].strip().lower()) in model.index,
        batting_first="A", innings={s: {"runs_p10_p50_p90": np.quantile(outcome["team_totals"][s], [.1,.5,.9]).tolist(),
                                     "mean_wickets": float(np.mean(outcome["wickets"][s]))} for s in "AB"},
        matchup_features={s: sum(f"matchup={p['id']}|{b['id']}" in model.index
                                 for p in sides[s] for b in attacks[other]) for s,other in (("A","B"),("B","A"))},
        style_coverage={p["id"]: [p.get("batting_hand"), p.get("bowling_style")]
                        for squad in sides.values() for p in squad})
    report["limitations"].append("Scenario XIs supplied in batting order. Style metadata alone does not adjust fitted probabilities.")
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("request", "model", "output"):
        cli.add_argument("--"+key, type=Path, required=True)
    args = cli.parse_args()
    raw = args.request.read_bytes()
    result = run(json.loads(raw), load_model(args.model))
    result.update(request_sha256=hashlib.sha256(raw).hexdigest(),
                  model_sha256=hashlib.sha256(args.model.read_bytes()).hexdigest())
    payload = json.dumps(result, allow_nan=False, indent=2)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(payload+"\n")


if __name__ == "__main__":
    main()
