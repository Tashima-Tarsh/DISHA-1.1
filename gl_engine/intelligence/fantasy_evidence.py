"""Auditable caller-attested fantasy team evidence and result arithmetic.

This contract proves schema, identity, chronology and arithmetic. It does not
authenticate screenshots, contest membership, a source, or forecast accuracy.
"""
import copy
import hashlib
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from . import research_records
from .contest_outcome import entry_ids_digest, points, timestamp

SCHEMA = "disha.fantasy.evidence.v1"
MATCH_ID = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
CANONICAL_PLAYER_ID = re.compile(r"^[a-f0-9]{8}$")
REQUIRED = {"schema_version", "attestation_status", "match_id", "platform", "contest_id",
            "entry_id", "contest_lock_at", "source", "team", "rules",
            "independently_verified", "actual_contest_rank_calibrated"}
OPTIONAL = {"display_players", "unresolved", "scoring_profile_status"}


def _optional_identifier(value, field):
    if value is not None and (not isinstance(value, str) or not value.strip() or len(value) > 200):
        raise ValueError("Invalid or unresolved " + field)
    return value


def _multiplier(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("Invalid " + field)
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid " + field) from exc
    if not number.is_finite():
        raise ValueError("Invalid " + field)
    return number


def _result_timestamp(value, *, now=None):
    parsed = timestamp(value)
    if parsed > (now or datetime.now(timezone.utc)):
        raise ValueError("Result timestamp cannot be in the future")
    return parsed


def validate_team_evidence(evidence):
    if not isinstance(evidence, dict) or not REQUIRED <= set(evidence) or set(evidence) - REQUIRED - OPTIONAL:
        raise ValueError("Exact fantasy evidence fields required")
    if evidence["schema_version"] != SCHEMA or evidence["attestation_status"] != "CALLER_ATTESTED":
        raise ValueError("Caller-attested evidence required")
    if not isinstance(evidence["match_id"], str) or not MATCH_ID.fullmatch(evidence["match_id"]):
        raise ValueError("Invalid match ID")
    if not isinstance(evidence["platform"], str) or not evidence["platform"].strip():
        raise ValueError("Platform required")
    if (evidence.get("scoring_profile_status") is not None
            and evidence["scoring_profile_status"] != "USER_CONFIGURED_DREAM11_INSTANCE"):
        raise ValueError("Unsupported fantasy scoring profile")
    if not isinstance(evidence["source"], str) or not evidence["source"].strip() or len(evidence["source"]) > 2000:
        raise ValueError("Evidence source required")
    for field in ("contest_id", "entry_id", "contest_lock_at"):
        _optional_identifier(evidence[field], field)
    if evidence["contest_lock_at"] is not None:
        timestamp(evidence["contest_lock_at"])
    for field in ("independently_verified", "actual_contest_rank_calibrated"):
        if evidence[field] is not False:
            raise ValueError("Caller-attested evidence cannot claim verification or calibration")
    team = evidence["team"]
    if not isinstance(team, dict) or set(team) != {"player_ids", "captain_id", "vice_captain_id"}:
        raise ValueError("Exact XI and C/VC required")
    ids = team["player_ids"]
    if (not isinstance(ids, list) or len(ids) != 11
            or any(not isinstance(pid, str) or not CANONICAL_PLAYER_ID.fullmatch(pid) for pid in ids)
            or len(set(ids)) != 11):
        raise ValueError("Eleven unique canonical player IDs required")
    captain, vice = team["captain_id"], team["vice_captain_id"]
    if captain not in ids or vice not in ids or captain == vice:
        raise ValueError("Distinct captain and vice-captain must belong to XI")
    rules = evidence["rules"]
    if not isinstance(rules, dict) or set(rules) != {"captain_multiplier", "vice_multiplier", "credit_target", "source"}:
        raise ValueError("Exact scoring and credit rules required")
    if not isinstance(rules["source"], str) or not rules["source"].strip() or len(rules["source"]) > 2000:
        raise ValueError("Scoring rule source required")
    captain_multiplier = _multiplier(rules["captain_multiplier"], "captain multiplier")
    vice_multiplier = _multiplier(rules["vice_multiplier"], "vice multiplier")
    if captain_multiplier != Decimal("2") or vice_multiplier != Decimal("1.5"):
        raise ValueError("This evidence contract supports explicitly supplied 2x/1.5x multipliers only")
    if _multiplier(rules["credit_target"], "credit target") <= 0:
        raise ValueError("Positive credit target required")
    if "display_players" in evidence:
        rows = evidence["display_players"]
        if not isinstance(rows, list) or len(rows) != 11:
            raise ValueError("Display metadata must contain 11 players")
        required_display = {"id", "name", "side", "role", "credits"}
        if any(not isinstance(row, dict) or set(row) != required_display for row in rows):
            raise ValueError("Invalid display player metadata")
        if any(not isinstance(row["id"], str) or row["id"] not in ids for row in rows):
            raise ValueError("Invalid display player metadata")
        if len({row["id"] for row in rows}) != 11 or any(
                not isinstance(row["name"], str) or not row["name"].strip()
                or row["side"] not in ("A", "B", "SIX", "REN")
                or row["role"] not in ("WK", "BAT", "AR", "BOWL")
                or _multiplier(row["credits"], "display credits") <= 0 for row in rows):
            raise ValueError("Invalid display player metadata")
    if "unresolved" in evidence:
        unresolved = evidence["unresolved"]
        if (not isinstance(unresolved, list)
                or any(not isinstance(field, str) or not field.strip() for field in unresolved)
                or len(set(unresolved)) != len(unresolved)):
            raise ValueError("Invalid unresolved metadata")
        for field in ("contest_id", "entry_id", "contest_lock_at"):
            if (field in unresolved) != (evidence[field] is None):
                raise ValueError("Resolved and unresolved metadata conflict: " + field)
    return copy.deepcopy(evidence)


def save_team(s3, bucket, owner, evidence):
    report = validate_team_evidence(evidence)
    request = {"mode": "CALLER_ATTESTED_TEAM", "evidence": report}
    return research_records.save(s3, bucket, owner, "team", report["match_id"], request, report)


def stored_team_digest(record):
    return hashlib.sha256(research_records.canonical(record)).hexdigest()


def reconcile_result(team_record, result, *, now=None):
    """Reconcile a loaded immutable team with supplied result evidence.

    The result and source remain caller-attested; a successful arithmetic check
    does not independently authenticate the contest or leaderboard.
    """
    if (not isinstance(team_record, dict) or team_record.get("kind") != "team"
            or team_record.get("request", {}).get("mode") != "CALLER_ATTESTED_TEAM"
            or not isinstance(team_record.get("record_id"), str)):
        raise ValueError("Immutable saved team record required")
    team = validate_team_evidence(team_record.get("report"))
    if team_record.get("match_id") != team["match_id"]:
        raise ValueError("Saved team record identity mismatch")
    required = {"match_id", "platform", "contest_id", "result_source", "result_at",
                "expected_entries", "target_entry_id", "player_points", "entries"}
    if not isinstance(result, dict) or set(result) != required:
        raise ValueError("Exact completed result evidence required")
    for field in ("match_id", "platform", "contest_id"):
        if result[field] != team[field]:
            raise ValueError("Result " + field + " does not match saved team")
    if team["entry_id"] is not None and result["target_entry_id"] != team["entry_id"]:
        raise ValueError("Result target_entry_id does not match saved entry")
    if not isinstance(result["result_source"], str) or not result["result_source"].strip():
        raise ValueError("Result source required")
    result_at = _result_timestamp(result["result_at"], now=now)
    saved_at = timestamp(team_record["recorded_at"])
    if team["contest_lock_at"] is not None:
        if saved_at >= timestamp(team["contest_lock_at"]):
            raise ValueError("Caller-attested saved record is not before contest lock")
        if result_at <= timestamp(team["contest_lock_at"]):
            raise ValueError("Result must follow contest lock")
    expected = result["expected_entries"]
    if type(expected) is not int or expected < 2 or not isinstance(result["entries"], list) or len(result["entries"]) != expected:
        raise ValueError("A complete leaderboard with exact entry count required")
    target_id = result["target_entry_id"]
    if not isinstance(target_id, str) or not target_id.strip():
        raise ValueError("Target entry ID required")
    ids = team["team"]["player_ids"]
    individual = result["player_points"]
    if not isinstance(individual, dict) or set(individual) != set(ids):
        raise ValueError("Final base fantasy points for every selected player required")
    base = {pid: points(value) for pid, value in individual.items()}
    computed = (sum(base.values()) + base[team["team"]["captain_id"]]
                + Decimal("0.5") * base[team["team"]["vice_captain_id"]])
    seen = set()
    higher = equal = 0
    for row in result["entries"]:
        if not isinstance(row, dict) or set(row) != {"entry_id", "actual_points"}:
            raise ValueError("Exact leaderboard entry required")
        entry_id = row["entry_id"]
        if not isinstance(entry_id, str) or not entry_id.strip() or entry_id in seen:
            raise ValueError("Distinct contest entry identities required")
        seen.add(entry_id)
        score = points(row["actual_points"])
        if entry_id == target_id and score != computed:
            raise ValueError("Target leaderboard points contradict saved XI/C/VC arithmetic")
        higher += score > computed
        equal += score == computed
    if target_id not in seen:
        raise ValueError("Saved target entry is absent from completed leaderboard")
    rank = 1 + higher
    return {
        "schema_version": "disha.fantasy.result-reconciliation.v1",
        "status": "COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED",
        "team_record_id": team_record["record_id"],
        "match_id": team["match_id"], "platform": team["platform"],
        "contest_id": team["contest_id"], "entry_id": team["entry_id"],
        "target_entry_id": target_id,
        "target_entry_association": ("SAVED_ENTRY_ID_MATCH" if team["entry_id"] is not None
                                     else "CALLER_ATTESTED_UNRESOLVED_SAVED_ENTRY_ID"),
        "result_at": result["result_at"],
        "result_source": result["result_source"], "actual_points": str(computed.normalize()),
        "rank": rank, "tied_entries": equal, "expected_entries": expected,
        "observed_entries": len(seen), "entry_ids_sha256": entry_ids_digest(seen),
        "sole_rank_one": rank == 1 and equal == 1,
        "tied_rank_one": rank == 1 and equal > 1,
        "stored_team_sha256": stored_team_digest(team_record),
        "result_evidence_sha256": hashlib.sha256(research_records.canonical(result)).hexdigest(),
        "source_independently_verified": False,
        "actual_contest_rank_calibrated": False,
        "guaranteed_future_rank_one": False,
    }
