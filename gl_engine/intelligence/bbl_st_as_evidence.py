"""BBL ST-vs-AS evidence gates and aligned C/VC arithmetic.

No player coefficients, roles, credits, XI or toss are inferred here. Historical
population fallback remains explicit and does not qualify contest predictions.
"""
import hashlib
import re

import numpy as np

ROLES = ("WK", "BAT", "AR", "BOWL")
ID = re.compile(r"^[0-9a-f]{8}$")


def identity_crosswalk(people_csv, requested):
    """Resolve provider IDs through the authoritative Cricsheet register."""
    import csv
    by_provider = {}
    by_id = {}
    for row in csv.DictReader(people_csv.splitlines()):
        if row.get("identifier"):
            by_id[row["identifier"]] = row
            for key in ("key_cricinfo", "key_cricinfo_2"):
                if row.get(key):
                    if row[key] in by_provider and by_provider[row[key]] != row["identifier"]:
                        raise ValueError("Ambiguous provider crosswalk")
                    by_provider[row[key]] = row["identifier"]
    result = []
    for player in requested:
        provider_id = str(player["provider_id"])
        pid = player.get("cricsheet_id") or by_provider.get(provider_id)
        if pid is not None and (not ID.fullmatch(pid) or pid not in by_id):
            raise ValueError("Invalid canonical identifier")
        resolved = pid is not None and str(by_id[pid].get("key_cricinfo")) == provider_id
        if not resolved and pid is not None and str(by_id[pid].get("key_cricinfo_2")) != provider_id:
            raise ValueError("Provider identity mismatch")
        result.append({**player, "provider_id": provider_id, "cricsheet_id": pid if resolved else None,
                       "status": "RESOLVED" if resolved else "UNRESOLVED_CANONICAL_IDENTITY"})
    return result


def model_coverage(artifact, evidence, identities):
    features = set(artifact["features"])
    players = evidence.get("players", {})
    return [{"name": row["name"], "cricsheet_id": row["cricsheet_id"],
             "identity": row["status"],
             "batter_feature": bool(pid and "batter=" + pid in features),
             "bowler_feature": bool(pid and "bowler=" + pid in features),
             "opportunity_evidence": bool(pid and pid in players),
             "mode": "FITTED" if pid and "batter=" + pid in features and "bowler=" + pid in features else "DECLARED_POPULATION_COLD_START",
             "invented_coefficients": False}
            for row in identities for pid in (row["cricsheet_id"],)]


def require_fixture_execution(fixture, identities, coverage):
    """HERO11 evidence is not supplied by ESPN cricket playing roles."""
    missing = []
    if fixture.get("provider_id") != "1545500" or fixture.get("competition") != "Big Bash League":
        raise ValueError("ST versus AS BBL fixture required")
    xi = fixture.get("playing_xi")
    if not isinstance(xi, dict) or any(len(xi.get(team, [])) != 11 for team in ("Sydney Thunder", "Adelaide Strikers")):
        missing.append("CONFIRMED_22_PLAYER_XI")
    toss = fixture.get("toss") or {}
    if not toss.get("winner_team") or toss.get("decision") not in ("bat", "bowl"):
        missing.append("CONFIRMED_TOSS_AND_DECISION")
    platform = fixture.get("hero11") or {}
    for field, label in (("credits", "VERIFIED_HERO11_CREDITS"),
                         ("roles", "VERIFIED_HERO11_ROLES"),
                         ("scoring_rules", "VERIFIED_HERO11_SCORING_RULES")):
        if not platform.get(field) or not platform.get("source"):
            missing.append(label)
    if any(row["status"] != "RESOLVED" for row in identities):
        missing.append("ALL_22_CANONICAL_IDENTITIES")
    if missing:
        return {"status": "EXECUTION_BLOCKED_MISSING_VERIFIED_EVIDENCE", "missing": sorted(set(missing)),
                "simulations_executed": 0, "lineups_saved": 0, "contest_rank_predictions_enabled": False}
    return {"status": "INPUTS_VERIFIED_EXECUTION_AUTHORIZED", "missing": [],
            "population_fallback_players": [row["cricsheet_id"] for row in coverage if row["mode"] != "FITTED"],
            "contest_rank_predictions_enabled": False}


def aligned_captaincy(samples, player_ids, selected, captain, vice_captain, *, captain_multiplier=2.0, vice_multiplier=1.5):
    """Return exact joint-team scores and independently verify C/VC arithmetic."""
    values = np.asarray(samples, dtype=float)
    if (values.ndim != 2 or values.shape[1] != 22 or len(player_ids) != 22
            or len(set(player_ids)) != 22 or len(selected) != 11
            or len(set(selected)) != 11 or not set(selected).issubset(player_ids)
            or not np.isfinite(values).all()):
        raise ValueError("Aligned finite joint samples and eleven distinct players required")
    if captain == vice_captain or captain not in selected or vice_captain not in selected:
        raise ValueError("Distinct selected captain and vice-captain required")
    if not captain_multiplier > vice_multiplier > 1:
        raise ValueError("Invalid HERO11 multipliers")
    index = {pid: i for i, pid in enumerate(player_ids)}
    weights = np.array([1.0 if pid in selected else 0.0 for pid in player_ids])
    weights[index[captain]] = captain_multiplier
    weights[index[vice_captain]] = vice_multiplier
    team = values @ weights
    expected = sum(values[:, index[pid]] * (captain_multiplier if pid == captain else vice_multiplier if pid == vice_captain else 1.0)
                   for pid in selected)
    if not np.allclose(team, expected, rtol=0, atol=1e-10):
        raise ValueError("Captaincy arithmetic mismatch")
    return {"simulations": len(values), "player_ids": player_ids, "team_scores": team,
            "captain_multiplier": captain_multiplier, "vice_multiplier": vice_multiplier,
            "arithmetic_recomputed": True,
            "joint_correlation": np.corrcoef(values, rowvar=False)}


def reconcile_research_lineup(team, prediction_players):
    """Reproduce existing optimizer objective separately from raw C/VC mean."""
    rules = team["rules"]
    players = team["players"]
    if team["mode"] not in ("GL", "SL") or len(players) != 11 or len({row["id"] for row in players}) != 11:
        raise ValueError("One legal eleven-player research lineup required")
    if sum(row["captain"] for row in players) != 1 or sum(row["vice_captain"] for row in players) != 1:
        raise ValueError("Distinct captain and vice-captain required")
    if sum(row["credits"] for row in players) > rules["credit_budget"]:
        raise ValueError("Credit budget exceeded")
    for role, (lower, upper) in rules["role_limits"].items():
        if not lower <= sum(row["role"] == role for row in players) <= upper:
            raise ValueError("Role bounds violated")
    for side in ("A", "B"):
        if sum(row["side"] == side for row in players) > rules["max_per_side"]:
            raise ValueError("Side cap violated")
    raw = 0.0
    adjusted = 0.0
    for row in players:
        prediction = prediction_players[row["id"]]
        multiplier = rules["captain_multiplier"] if row["captain"] else rules["vice_multiplier"] if row["vice_captain"] else 1.0
        raw += multiplier * prediction["mean"]
        if team["mode"] == "GL":
            score = prediction["mean"] + 0.5 * (prediction["quantiles"][2] - prediction["mean"]) - team["ownership_weight"] * row["ownership"] / 100
        else:
            score = prediction["mean"] + 0.5 * (prediction["quantiles"][0] - prediction["mean"])
        adjusted += multiplier * score
    if not np.isclose(raw, team["modeled_partial_score_mean"], atol=1e-8, rtol=0) or not np.isclose(adjusted, team["objective"], atol=1e-8, rtol=0):
        raise ValueError("Saved optimizer or C/VC arithmetic mismatch")
    return {"legal_under_declared_research_rules": True, "cvc_weighted_raw_mean": float(raw),
            "documented_optimizer_objective": float(adjusted), "rank_probability": team["rank_probability"],
            "official_platform_roles_credits_verified": False}


def digest(value):
    import json
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
