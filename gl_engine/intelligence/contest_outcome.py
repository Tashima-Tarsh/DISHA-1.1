"""Post-lock reconciliation of a saved GL selection with supplied final evidence.

This proves arithmetic and saved-selection consistency, not source authenticity.
The result/lock evidence must come from an actual completed contest.
"""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import math

from .research_records import canonical


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timezone-aware timestamp required")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timezone-aware timestamp required")
    return parsed


def points(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("Numeric fantasy points required")
    try:
        v = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid fantasy points") from exc
    if not v.is_finite() or abs(v) > 10_000_000 or v.as_tuple().exponent < -6:
        raise ValueError("Invalid bounded fantasy points")
    return v


def entry_ids_digest(ids):
    return hashlib.sha256(canonical(sorted(ids))).hexdigest()


def reconcile(team, analysis, evidence, *, now=None):
    required = {"platform", "contest_id", "match_id", "contest_lock_at", "result_at",
                "result_source", "expected_entries", "target_entry_id", "target_lineup",
                "player_points", "entries"}
    if not isinstance(evidence, dict) or set(evidence) != required:
        raise ValueError("Exact final contest evidence required")
    for key in ("contest_id", "match_id", "result_source", "target_entry_id"):
        if not isinstance(evidence[key], str) or not evidence[key].strip():
            raise ValueError("Explicit contest identity and result source required")
    if evidence["platform"] != "Dream11":
        raise ValueError("This reconciliation uses the Dream11 scoring profile")
    if (team.get("kind") != "team" or analysis.get("kind") != "analysis"
            or team.get("forecast_id") != analysis.get("record_id")
            or team.get("match_id") != evidence["match_id"]
            or analysis.get("match_id") != evidence["match_id"]):
        raise ValueError("Saved team and analysis must match the contest match")
    lock, final = timestamp(evidence["contest_lock_at"]), timestamp(evidence["result_at"])
    if not timestamp(analysis["recorded_at"]) <= timestamp(team["recorded_at"]) < lock < final <= (now or datetime.now(timezone.utc)):
        raise ValueError("Analysis, team, contest lock and completed result chronology violated")
    report, request = team["report"], team["request"]
    if request.get("mode") != "GL_JOINT" or report.get("constraints_verified") is not True:
        raise ValueError("Saved validated joint GL selection required")
    rules = request["rules"]
    if points(rules["captain_multiplier"]) != 2 or points(rules["vice_multiplier"]) != Decimal("1.5"):
        raise ValueError("Saved lineup must use Dream11 C/VC multipliers")
    ids = [p["id"] for p in report["players"]]
    target = evidence["target_lineup"]
    if (not isinstance(target, dict) or set(target) != {"player_ids", "captain_id", "vice_captain_id"}
            or not isinstance(target["player_ids"], list) or len(ids) != 11
            or len(set(ids)) != 11 or any(not isinstance(p, str) for p in target["player_ids"])
            or len(target["player_ids"]) != 11 or set(target["player_ids"]) != set(ids)
            or target["captain_id"] != report["captain"] or target["vice_captain_id"] != report["vice_captain"]
            or target["captain_id"] == target["vice_captain_id"]
            or target["captain_id"] not in ids or target["vice_captain_id"] not in ids):
        raise ValueError("Observed XI and C/VC must match the immutable saved selection")
    individual = evidence["player_points"]
    if not isinstance(individual, dict) or set(individual) != set(ids):
        raise ValueError("Final base fantasy points for every selected player required")
    base = {p: points(v) for p, v in individual.items()}
    computed = sum(base.values()) + base[target["captain_id"]] + base[target["vice_captain_id"]] * Decimal("0.5")
    expected, entries = evidence["expected_entries"], evidence["entries"]
    if type(expected) is not int or expected < 2 or not isinstance(entries, list) or len(entries) != expected:
        raise ValueError("Full completed leaderboard with exact entry count required")
    seen = set()
    higher = equal = 0
    own = evidence["target_entry_id"]
    for row in entries:
        if not isinstance(row, dict) or set(row) != {"entry_id", "actual_points"}:
            raise ValueError("Exact final leaderboard entry required")
        eid = row["entry_id"]
        if not isinstance(eid, str) or not eid.strip() or eid in seen:
            raise ValueError("Distinct contest entry identities required")
        seen.add(eid)
        score = points(row["actual_points"])
        if eid == own and score != computed:
            raise ValueError("Target leaderboard points contradict Dream11 XI/C/VC arithmetic")
        higher += score > computed
        equal += score == computed
    if own not in seen:
        raise ValueError("Saved target entry is absent from final leaderboard")
    rank = 1 + higher
    ids_digest = entry_ids_digest(seen)
    sole, tied = rank == 1 and equal == 1, rank == 1 and equal > 1
    verification = {
        "status": "UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION",
        "qualified": False,
    }
    field = request.get("contest_field_evidence", {})
    estimate = report.get("rank_estimate", {})
    if (field.get("target_entry_id") == own and field.get("entry_ids_sha256") == ids_digest
            and estimate.get("expected_entries") == expected and estimate.get("scenario_partition") == "AUDIT_ONLY"
            and estimate.get("field_coverage") == "CALLER_ATTESTED_COUNT_MATCH"
            and timestamp(field["observed_at"]) < timestamp(analysis["recorded_at"])):
        p, q = (Decimal(str(estimate[k])) for k in ("sole_rank_one_probability", "tied_first_probability"))
        if not (p.is_finite() and q.is_finite() and 0 <= p <= 1 and 0 <= q <= 1 and p+q <= Decimal("1.000000000001")):
            raise ValueError("Invalid frozen rank probabilities")
        top5 = Decimal(str(estimate["top_5_probability"])) if "top_5_probability" in estimate else None
        top10 = Decimal(str(estimate["probabilities"]["top_10"]["probability"])) if "top_10" in estimate.get("probabilities", {}) else None
        top1pct = Decimal(str(estimate["probabilities"]["top_1_percent"]["probability"])) if "top_1_percent" in estimate.get("probabilities", {}) else None
        top10_actual, top1pct_actual = rank <= 10, rank <= max(1, math.ceil(expected * .01))
        if ((top5 is not None and (not top5.is_finite() or not 0 <= top5 <= 1))
                or (top10 is not None and (not top10.is_finite() or not 0 <= top10 <= 1))
                or (top1pct is not None and (not top1pct.is_finite() or not 0 <= top1pct <= 1))):
            raise ValueError("Invalid frozen top-rank probabilities")
        verification = {"status": "SINGLE_SUPPLIED_CONTEST_CALIBRATION_OBSERVATION",
                        "predicted_sole_probability": float(p), "predicted_tied_probability": float(q),
                        "sole_brier": float((p-int(sole))**2), "tied_brier": float((q-int(tied))**2),
                        "predicted_top_5_probability": float(top5) if top5 is not None else None,
                        "top_5_brier": float((top5-int(rank <= 5))**2) if top5 is not None else None,
                        "predicted_top_10_probability": float(top10) if top10 is not None else None,
                        "top_10_brier": float((top10-int(top10_actual))**2) if top10 is not None else None,
                        "predicted_top_1_percent_probability": float(top1pct) if top1pct is not None else None,
                        "top_1_percent_brier": float((top1pct-int(top1pct_actual))**2) if top1pct is not None else None,
                        "qualified": False}
    elif ("contest_simulation" in request and
          report.get("modeled_rank_estimate",{}).get("status") == "MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED"):
        # The generated field is a forecast distribution, not a claim that its
        # sampled opponent IDs are real. Compare its frozen rank frequencies
        # with the actual rank of the same saved team and same contest size.
        model=report["modeled_rank_estimate"]
        if (request["contest_simulation"].get("spots") == expected
                and model.get("contest_spots") == expected
                and model.get("generated_opponent_entries") == expected-1
                and model.get("scenario_partition") == "AUDIT_ONLY"
                and model.get("selection_and_audit_fields_independent") is True):
            p,q=(Decimal(str(model[k])) for k in ("sole_rank_one_frequency","tied_rank_one_frequency"))
            if not (p.is_finite() and q.is_finite() and 0 <= p <= 1 and 0 <= q <= 1 and p+q <= Decimal("1.000000000001")):
                raise ValueError("Invalid frozen modeled rank frequencies")
            top5 = Decimal(str(model["top_5_frequency"])) if "top_5_frequency" in model else None
            top10 = Decimal(str(model["top_10_frequency"])) if "top_10_frequency" in model else None
            top1pct = Decimal(str(model["top_1_percent_frequency"])) if "top_1_percent_frequency" in model else None
            top10_actual, top1pct_actual = rank <= 10, rank <= max(1, math.ceil(expected * .01))
            if ((top5 is not None and (not top5.is_finite() or not 0 <= top5 <= 1))
                or (top10 is not None and (not top10.is_finite() or not 0 <= top10 <= 1))
                    or (top1pct is not None and (not top1pct.is_finite() or not 0 <= top1pct <= 1))):
                raise ValueError("Invalid modeled top-rank frequencies")
            verification={"status":"SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION",
                          "predicted_sole_probability":float(p),"predicted_tied_probability":float(q),
                          "sole_brier":float((p-int(sole))**2),"tied_brier":float((q-int(tied))**2),
                          "predicted_top_5_probability":float(top5) if top5 is not None else None,
                          "top_5_brier":float((top5-int(rank <= 5))**2) if top5 is not None else None,
                          "predicted_top_10_probability":float(top10) if top10 is not None else None,
                          "top_10_brier":float((top10-int(top10_actual))**2) if top10 is not None else None,
                          "predicted_top_1_percent_probability":float(top1pct) if top1pct is not None else None,
                          "top_1_percent_brier":float((top1pct-int(top1pct_actual))**2) if top1pct is not None else None,
                          "qualified":False}
    return {
        "schema_version": "disha.contest.outcome.v1",
        "status": "COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED",
        "platform": evidence["platform"], "contest_id": evidence["contest_id"],
        "match_id": evidence["match_id"], "team_record_id": team["record_id"],
        "analysis_record_id": analysis["record_id"], "target_entry_id": own,
        "team_recorded_at": team["recorded_at"], "contest_lock_at": evidence["contest_lock_at"],
        "result_at": evidence["result_at"], "result_source": evidence["result_source"],
        "actual_points": str(computed), "rank": rank, "tied_entries": equal,
        "sole_rank_one": sole, "tied_rank_one": tied, "expected_entries": expected,
        "observed_entries": len(seen), "entry_ids_sha256": ids_digest,
        "selection_and_score_reconciled": True,
        "stored_team_sha256": hashlib.sha256(canonical(team)).hexdigest(),
        "result_evidence_sha256": hashlib.sha256(canonical(evidence)).hexdigest(),
        "source_independently_verified": False, "contest_lock_independently_verified": False,
        "calibration": verification, "guaranteed_future_rank_one": False,
    }

