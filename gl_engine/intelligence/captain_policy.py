"""Captain bowling-change policy fitted from observed over sequences.

Empirical tables (counts from supplied Cricsheet docs): probability the
bowler changes next over conditional on (wicket fell in previous over,
previous-over runs bucket), bowler-repeat rates by over phase, and death-over
usage. Field-setting recommendations for new vs settled batters are labelled
conventional heuristics (field settings are not in Cricsheet), not learned.
Power Surge (BBL) events are likewise not in generic archives: the policy
exposes them as explicit caller-supplied windows.
"""
from collections import defaultdict


def _over_summaries(doc):
    for inn in doc.get("innings", []):
        overs = []
        for over in inn.get("overs", []):
            bowlers = set(); runs = wkts = 0
            for d in over.get("deliveries", []):
                bowlers.add(d.get("bowler"))
                runs += d.get("runs", {}).get("total", 0)
                wkts += len(d.get("wickets", []))
            overs.append({"over": int(over.get("over", 0)), "bowler": next(iter(bowlers), None),
                          "runs": runs, "wickets": wkts})
        yield overs


def fit_captain_policy(documents):
    change = defaultdict(lambda: [0, 0])  # key -> [changes, total]
    repeat_by_phase = defaultdict(lambda: [0, 0])
    death_bowler_overs = defaultdict(int)
    for doc in documents:
        for overs in _over_summaries(doc):
            for prev, cur in zip(overs, overs[1:]):
                if prev["bowler"] is None or cur["bowler"] is None:
                    continue
                key = (prev["wickets"] > 0, "expensive>=12" if prev["runs"] >= 12 else "normal")
                change[key][1] += 1
                if cur["bowler"] != prev["bowler"]:
                    change[key][0] += 1
                phase = "powerplay" if cur["over"] < 6 else "middle" if cur["over"] < 15 else "death"
                repeat_by_phase[phase][1] += 1
                if cur["bowler"] == prev["bowler"]:
                    repeat_by_phase[phase][0] += 1
            for o in overs:
                if o["over"] >= 15 and o["bowler"]:
                    death_bowler_overs[o["bowler"]] += 1
    table = {str(k): {"change_probability": c / n if n else None, "n": n} for k, (c, n) in change.items()}
    repeats = {k: {"repeat_probability": c / n if n else None, "n": n} for k, (c, n) in repeat_by_phase.items()}
    return {"change_after_wicket_expensive": table, "repeat_by_phase": repeats,
            "top_death_bowlers_by_overs": dict(sorted(death_bowler_overs.items(), key=lambda kv: -kv[1])[:20]),
            "status": "EMPIRICAL_FIT_FROM_SUPPLIED_ARCHIVE",
            "field_settings": "NOT_IN_DATA: attacking-for-new-batter / defensive-for-settled are conventional heuristics, exposed in recommend_field()",
            "power_surge": "NOT_IN_GENERIC_ARCHIVES: caller supplies surge windows explicitly"}


def recommend_field(batter_balls_faced: int):
    """Conventional (unlearned) field posture by batter settledness."""
    if batter_balls_faced is None:
        return {"posture": "unknown_balls_faced", "source": "heuristic_input_missing"}
    if batter_balls_faced < 6:
        return {"posture": "attacking_new_batter", "source": "conventional_heuristic_not_learned"}
    return {"posture": "defensive_settled_batter", "source": "conventional_heuristic_not_learned"}


def batting_order_move(player_balls_faced, *, promote_threshold_balls=600):
    """Promotion/demotion suggestion plumbing from opportunity evidence."""
    if player_balls_faced is None:
        return {"move": "unknown", "source": "insufficient_opportunity_evidence"}
    return {"move": "promote_candidate" if player_balls_faced >= promote_threshold_balls else "hold",
            "source": "opportunity_threshold_not_fit"}


def fit_workload_effect(documents):
    """Runs conceded per ball by a bowler's over-number within the innings
    (1st, 2nd, ... over bowled by that bowler) - empirical fatigue curve."""
    from collections import defaultdict as _dd
    by_n = _dd(lambda: [0, 0])  # bowler_over_index -> [runs, legal_balls]
    for doc in documents:
        for inn in doc.get("innings", []):
            bowler_over_count = _dd(int)
            per_over = {}
            for over in inn.get("overs", []):
                bowlers = {d.get("bowler") for d in over.get("deliveries", [])}
                bowler = next(iter(bowlers), None)
                if not bowler:
                    continue
                bowler_over_count[bowler] += 1
                idx = bowler_over_count[bowler]
                for d in over.get("deliveries", []):
                    if d.get("extras", {}).get("wides") or d.get("extras", {}).get("noballs"):
                        continue
                    by_n[idx][0] += d.get("runs", {}).get("total", 0)
                    by_n[idx][1] += 1
    return {str(k): {"runs_per_ball": r / b if b else None, "legal_balls": b}
            for k, (r, b) in sorted(by_n.items())}
