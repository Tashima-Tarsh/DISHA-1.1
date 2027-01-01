"""Bounded portfolio-policy ablation with explicit frozen candidates.

Only predeclared candidate generation/selection changes are supported. Actual
points are diagnostics for evaluation, never inputs to candidate construction.
"""
from __future__ import annotations


def candidate_teams(candidates: list[dict], *, max_c=None, max_vc=None,
                    require_same_team=False, max_exposure=None,
                    max_teams=5, ranking="MAX") -> list[dict]:
    """Apply one frozen policy and return selected candidates in deterministic order."""
    if ranking not in ("MAX", "P95", "P99"):
        raise ValueError("Unsupported frozen ranking policy")
    if max_teams < 1:
        raise ValueError("Invalid portfolio size")
    eligible = []
    for candidate in candidates:
        if max_c is not None and candidate["c_pct"] > max_c:
            continue
        if max_vc is not None and candidate["vc_pct"] > max_vc:
            continue
        if require_same_team and candidate["c_team"] != candidate["vc_team"]:
            continue
        eligible.append(candidate)
    eligible.sort(key=lambda candidate: (-float(candidate[ranking.lower()]),
                                        candidate["c"], candidate["vc"], candidate["players"]))
    if max_exposure is None:
        return eligible[:max_teams]
    chosen = []
    usage = {}
    for candidate in eligible:
        if any(usage.get(name, 0) >= max_exposure for name in candidate["players"]):
            continue
        chosen.append(candidate)
        for name in candidate["players"]:
            usage[name] = usage.get(name, 0) + 1
        if len(chosen) == max_teams:
            break
    return chosen


def portfolio_outcome(teams: list[dict], actual: dict[str, float], winner: dict) -> dict:
    """Evaluate actual points and Rank-1 overlap without deriving rank probability."""
    rows = []
    for team in teams:
        values = [actual[name] for name in team["players"]]
        captain = max(range(11), key=lambda index: values[index])
        vice = max((index for index in range(11) if index != captain), key=lambda index: values[index])
        points = sum(values) + values[captain] + .5 * values[vice]
        rows.append({"captain": team["c"], "vice_captain": team["vc"],
                     "actual_cvc_upper_bound": points,
                     "rank1_overlap": len(set(team["players"]) & set(winner["players"])),
                     "cvc_match": team["c"] == winner["c"] and team["vc"] == winner["vc"]})
    return {"teams": rows, "best_actual_cvc_upper_bound": max((row["actual_cvc_upper_bound"] for row in rows), default=None),
            "best_rank1_overlap": max((row["rank1_overlap"] for row in rows), default=None),
            "rank1_cvc_hits": sum(row["cvc_match"] for row in rows)}
