"""Operational gate for conditional, auditable rank-1-targeted fantasy forecasts.

This module validates rules, participant evidence and output claims. It does not
train a model, authenticate a platform, or establish actual contest-rank calibration.
"""
from decimal import Decimal, InvalidOperation
import re

ROLES = ("WK", "BAT", "AR", "BOWL")
PLAYER_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
COLD_START_STATUSES = {"PROVIDER_ONLY_COLD_START", "PROVIDER_ONLY_COLD_START_NO_HISTORICAL_ID"}


def decimal(value, field):
    if isinstance(value, bool):
        raise ValueError("Invalid " + field)
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid " + field) from exc
    if not number.is_finite():
        raise ValueError("Invalid " + field)
    return number


def validate_rules(rules):
    if not isinstance(rules, dict):
        raise ValueError("Explicit match rules required")
    required = {"source", "minimum_credits", "maximum_credits", "max_per_side",
                "role_limits", "captain_multiplier", "vice_multiplier"}
    if set(rules) != required or not isinstance(rules["source"], str) or not rules["source"].strip():
        raise ValueError("Exact sourced match rules required")
    minimum = decimal(rules["minimum_credits"], "minimum credits")
    maximum = decimal(rules["maximum_credits"], "maximum credits")
    if minimum <= 0 or minimum > maximum:
        raise ValueError("Invalid match credit interval")
    if type(rules["max_per_side"]) is not int or not 6 <= rules["max_per_side"] <= 10:
        raise ValueError("Invalid per-side limit")
    if decimal(rules["captain_multiplier"], "captain multiplier") != Decimal("2"):
        raise ValueError("Captain multiplier must be 2")
    if decimal(rules["vice_multiplier"], "vice multiplier") != Decimal("1.5"):
        raise ValueError("Vice multiplier must be 1.5")
    limits = rules["role_limits"]
    if not isinstance(limits, dict) or set(limits) != set(ROLES):
        raise ValueError("Exact role limits required")
    for role in ROLES:
        bounds = limits[role]
        if (not isinstance(bounds, (list, tuple)) or len(bounds) != 2
                or any(type(value) is not int for value in bounds)
                or not 0 <= bounds[0] <= bounds[1] <= 11):
            raise ValueError("Invalid role limit: " + role)
    return {**rules, "minimum_credits": minimum, "maximum_credits": maximum}


def validate_players(players):
    if not isinstance(players, list) or not players:
        raise ValueError("Player evidence required")
    result = {}
    required = {"id", "name", "side", "role", "credits", "eligible", "evidence_status", "source"}
    for player in players:
        if not isinstance(player, dict) or not required <= set(player) or set(player) - required - {"model_covered", "withdrawn"}:
            raise ValueError("Exact player evidence required")
        pid = player["id"]
        if not isinstance(pid, str) or not PLAYER_ID.fullmatch(pid) or pid in result:
            raise ValueError("Unique player identity required")
        if not isinstance(player["name"], str) or not player["name"].strip():
            raise ValueError("Player display name required")
        if not isinstance(player["side"], str) or not player["side"].strip():
            raise ValueError("Player side required")
        if player["role"] not in ROLES or type(player["eligible"]) is not bool:
            raise ValueError("Valid role and eligibility required")
        if "withdrawn" in player and type(player["withdrawn"]) is not bool:
            raise ValueError("Withdrawn flag must be boolean")
        if not isinstance(player["evidence_status"], str) or not player["evidence_status"].strip():
            raise ValueError("Player evidence status required")
        if not isinstance(player["source"], str) or not player["source"].strip():
            raise ValueError("Player evidence source required")
        credits = decimal(player["credits"], "player credits")
        if credits <= 0:
            raise ValueError("Positive player credits required")
        if "model_covered" in player and type(player["model_covered"]) is not bool:
            raise ValueError("Model coverage flag must be boolean")
        result[pid] = {**player, "credits": credits,
                       "eligible": player["eligible"] and not player.get("withdrawn", False)}
    return result


def validate_final_participant_pool(by_id, final_participants):
    if final_participants is None:
        return
    if (not isinstance(final_participants, list)
            or len(final_participants) != len(set(final_participants))
            or any(pid not in by_id or not by_id[pid]["eligible"] for pid in final_participants)):
        raise ValueError("Final participants must be unique eligible player identities")
    eligible = {pid for pid, player in by_id.items() if player["eligible"]}
    if set(final_participants) != eligible:
        raise ValueError("A complete final participant pool containing every eligible player is required")
    if len(eligible) < 11:
        raise ValueError("Insufficient final participants")


def evaluate_forecast_input(*, players, rules, final_participants):
    validate_rules(rules)
    by_id = validate_players(players)
    validate_final_participant_pool(by_id, final_participants)
    cold = sorted(pid for pid, player in by_id.items()
                  if player["evidence_status"] in COLD_START_STATUSES or player.get("model_covered") is False)
    return {
        "status": "CONDITIONAL_SQUAD_FORECAST" if final_participants is None else "READY_FOR_CONDITIONAL_LINEUP",
        "confirmed_participants": final_participants is not None,
        "eligible_player_ids": sorted(pid for pid, player in by_id.items() if player["eligible"]),
        "final_participant_ids": final_participants,
        "cold_start_ids": cold,
        "uncertain_player_ids": sorted(pid for pid, player in by_id.items()
                                      if player["evidence_status"] != "SCORECARD_ID_CONFIRMED_HISTORICAL_ALIAS"),
        "actual_contest_rank_calibrated": False,
    }


def validate_candidate(candidate, *, players, rules, final_participants=None):
    validate_rules(rules)
    by_id = validate_players(players)
    if not isinstance(candidate, dict) or set(candidate) != {"player_ids", "captain_id", "vice_captain_id"}:
        raise ValueError("Exact candidate XI and C/VC required")
    ids = candidate["player_ids"]
    if not isinstance(ids, list) or len(ids) != 11 or len(set(ids)) != 11:
        raise ValueError("Eleven unique players required")
    if any(pid not in by_id for pid in ids):
        raise ValueError("Unknown player identity")
    if any(not by_id[pid]["eligible"] for pid in ids):
        raise ValueError("All selected players must be eligible")
    if final_participants is not None:
        if any(pid not in final_participants for pid in ids):
            raise ValueError("Candidate must only contain final participants")
        validate_final_participant_pool(by_id, final_participants)
    captain, vice = candidate["captain_id"], candidate["vice_captain_id"]
    if captain not in ids or vice not in ids or captain == vice:
        raise ValueError("Distinct captain and vice-captain required")
    credits = sum((by_id[pid]["credits"] for pid in ids), Decimal(0))
    if not Decimal(str(rules["minimum_credits"])) <= credits <= Decimal(str(rules["maximum_credits"])):
        raise ValueError("Candidate outside match credit interval")
    sides = {}
    for pid in ids:
        side = by_id[pid]["side"]
        sides[side] = sides.get(side, 0) + 1
        if sides[side] > rules["max_per_side"]:
            raise ValueError("Candidate exceeds per-side limit")
    counts = {role: sum(by_id[pid]["role"] == role for pid in ids) for role in ROLES}
    for role, (minimum, maximum) in rules["role_limits"].items():
        if not minimum <= counts[role] <= maximum:
            raise ValueError("Candidate role limit violated: " + role)
    return {
        **candidate, "credits": str(credits), "side_counts": sides,
        "role_counts": counts, "conditional": final_participants is None,
        "final_participant_ids": final_participants,
        "eligible_player_ids": sorted(pid for pid, player in by_id.items() if player["eligible"]),
        "cold_start_ids": sorted(pid for pid, player in by_id.items()
                                 if player["evidence_status"] in COLD_START_STATUSES
                                 or player.get("model_covered") is False),
        "uncertain_player_ids": sorted(pid for pid, player in by_id.items()
                                      if player["evidence_status"] != "SCORECARD_ID_CONFIRMED_HISTORICAL_ALIAS"),
        "forecast_status": "CONDITIONAL_SQUAD_FORECAST" if final_participants is None else "READY_FOR_CONDITIONAL_LINEUP",
        "player_evidence": {pid: {**by_id[pid], "credits": str(by_id[pid]["credits"])} for pid in ids},
    }


def lineup_points(candidate, player_points):
    if not isinstance(candidate, dict) or not isinstance(player_points, dict):
        raise ValueError("Candidate and player points required")
    ids = candidate["player_ids"]
    if set(player_points) != set(ids):
        raise ValueError("Exact base points for every selected player required")
    points = {pid: decimal(player_points[pid], "player points") for pid in ids}
    return (sum(points.values()) + points[candidate["captain_id"]]
            + Decimal("0.5") * points[candidate["vice_captain_id"]])


def build_forecast_report(*, readiness, candidates, player_summaries, provenance):
    if not isinstance(readiness, dict) or readiness.get("status") not in {
            "CONDITIONAL_SQUAD_FORECAST", "READY_FOR_CONDITIONAL_LINEUP"}:
        raise ValueError("Valid readiness result required")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("At least one validated candidate required")
    if not isinstance(provenance, dict) or not provenance:
        raise ValueError("Forecast provenance required")
    if not isinstance(provenance.get("rules"), dict):
        raise ValueError("Complete forecast rules required in provenance")
    validate_rules(provenance["rules"])
    final_ids = readiness.get("final_participant_ids")
    eligible_ids = readiness.get("eligible_player_ids")
    if readiness.get("confirmed_participants") is True:
        if (not isinstance(final_ids, list) or not isinstance(eligible_ids, list)
                or len(final_ids) != len(set(final_ids))
                or set(final_ids) != set(eligible_ids)):
            raise ValueError("A complete final participant pool containing every eligible player is required")
    elif readiness.get("confirmed_participants") is not False:
        raise ValueError("Participant confirmation status must be boolean")
    for candidate in candidates:
        if (not isinstance(candidate, dict)
                or set(candidate) != {"player_ids", "captain_id", "vice_captain_id",
                                    "credits", "side_counts", "role_counts", "conditional",
                                    "final_participant_ids", "eligible_player_ids",
                                    "cold_start_ids", "uncertain_player_ids", "forecast_status",
                                    "player_evidence"}
                or not isinstance(candidate["player_ids"], list)
                or len(candidate["player_ids"]) != len(set(candidate["player_ids"]))
                or len(candidate["player_ids"]) != 11
                or candidate["captain_id"] not in candidate["player_ids"]
                or candidate["vice_captain_id"] not in candidate["player_ids"]
                or candidate["captain_id"] == candidate["vice_captain_id"]):
            raise ValueError("validated candidate metadata is incomplete or inconsistent")
        if not isinstance(candidate.get("player_evidence"), dict):
            raise ValueError("Candidate metadata requires validated player evidence")
        evidence = candidate["player_evidence"]
        for pid in candidate["player_ids"]:
            if pid not in evidence:
                raise ValueError("Candidate metadata missing player evidence")
        credits = decimal(candidate["credits"], "candidate credits")
        if credits != sum((decimal(evidence[pid]["credits"], "player credits") for pid in candidate["player_ids"]), Decimal(0)):
            raise ValueError("Candidate metadata credits contradict player evidence")
        side_counts = {}
        for pid in candidate["player_ids"]:
            side = evidence[pid]["side"]
            side_counts[side] = side_counts.get(side, 0) + 1
        if candidate["side_counts"] != side_counts:
            raise ValueError("Candidate metadata contradicts side counts")
        if any(count > provenance["rules"]["max_per_side"] for count in side_counts.values()):
            raise ValueError("Candidate metadata exceeds per-side limit")
        role_counts = {role: sum(evidence[pid]["role"] == role for pid in candidate["player_ids"]) for role in ROLES}
        if candidate["role_counts"] != role_counts:
            raise ValueError("Candidate metadata contradicts role counts")
        for role, (minimum, maximum) in provenance["rules"]["role_limits"].items():
            if not minimum <= role_counts[role] <= maximum:
                raise ValueError("Candidate metadata role limit violated: " + role)
        if any(not evidence[pid]["eligible"] for pid in candidate["player_ids"]):
            raise ValueError("Candidate metadata contains ineligible player")
        if candidate["forecast_status"] != readiness["status"]:

            raise ValueError("Candidate metadata contradicts forecast readiness")
        if candidate["conditional"] != (not readiness["confirmed_participants"]):
            raise ValueError("Candidate metadata contradicts participant confirmation")
        if candidate["final_participant_ids"] != readiness["final_participant_ids"]:
            raise ValueError("Candidate metadata contradicts final participants")
        if candidate["eligible_player_ids"] != readiness["eligible_player_ids"]:
            raise ValueError("Candidate metadata contradicts eligible player pool")
        if candidate["cold_start_ids"] != readiness["cold_start_ids"]:
            raise ValueError("Candidate metadata contradicts cold-start evidence")
        if candidate["uncertain_player_ids"] != readiness["uncertain_player_ids"]:
            raise ValueError("Candidate metadata contradicts uncertain-player evidence")
        if any(pid not in readiness["eligible_player_ids"] for pid in candidate["player_ids"]):
            raise ValueError("Candidate metadata contains unknown or ineligible player")
        if readiness["confirmed_participants"] and any(
                pid not in readiness["final_participant_ids"] for pid in candidate["player_ids"]):
            raise ValueError("Candidate metadata contains a non-final participant")
        credits = decimal(candidate["credits"], "candidate credits")
        if not decimal(provenance["rules"]["minimum_credits"], "minimum credits") <= credits <= decimal(provenance["rules"]["maximum_credits"], "maximum credits"):
            raise ValueError("Candidate metadata credits contradict match rules")
    if not isinstance(player_summaries, list) or not player_summaries:
        raise ValueError("Player forecast summaries required")
    for player in player_summaries:
        if not isinstance(player, dict) or "id" not in player:
            raise ValueError("Player summary identity required")
        for field in ("mean", "p50", "p90", "p95"):
            if field in player:
                decimal(player[field], field)
    return {
        "schema_version": "disha.production-workflow.forecast.v1",
        "engine_status": "ENGINE_OPERATIONAL",
        "forecast_status": readiness["status"],
        "confirmed_participants": readiness["confirmed_participants"],
        "cold_start_ids": readiness["cold_start_ids"],
        "uncertain_player_ids": readiness["uncertain_player_ids"],
        "eligible_player_ids": readiness["eligible_player_ids"],
        "final_participant_ids": readiness["final_participant_ids"],
        "player_summaries": player_summaries,
        "candidates": candidates,
        "provenance": provenance,
        "rank_objective": {"primary": "SOLE_RANK_ONE", "secondary": "TOP_FIVE", "guaranteed": False},
        "actual_contest_rank_calibrated": False,
        "guaranteed_rank_one": False,
    }


def modeled_rank_summary(*, sole_first, top_5, scenarios, field_model):
    if any(type(value) is not int or value < 0 for value in (sole_first, top_5, scenarios)):
        raise ValueError("Nonnegative modeled counts required")
    if scenarios <= 0 or not 0 <= sole_first <= top_5 <= scenarios:
        raise ValueError("Inconsistent modeled rank counts")
    if not isinstance(field_model, str) or not field_model.strip():
        raise ValueError("Modeled field source required")
    return {
        "status": "MODELED_CONTEST_NOT_OBSERVED_OR_CALIBRATED",
        "field_model": field_model,
        "sole_rank_one_frequency": str(Decimal(sole_first) / Decimal(scenarios)),
        "top_5_frequency": str(Decimal(top_5) / Decimal(scenarios)),
        "scenarios": scenarios,
        "rank_probability_calibrated": False,
    }
