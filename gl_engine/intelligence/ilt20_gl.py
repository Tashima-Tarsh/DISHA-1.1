"""ILT20 Grand League caller-fixture inputs and prospective contest evidence.

No live XI, credits, opponent rosters or ranks are inferred. Missing numeric
skill evidence is not silently replaced with zero player ability.
"""
from datetime import datetime, timezone
import hashlib
import json
import re

ROLES = ("WK", "BAT", "AR", "BOWL")
CANONICAL_ID = re.compile(r"^[0-9a-f]{8}$")
PROVIDER_ID = re.compile(r"^espncricinfo:[0-9]+$")


def _timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timezone-aware fixture timestamps required")
    return result


def validate_fixture(fixture):
    if fixture.get("competition") != "International League T20" or fixture.get("format") != "T20" or fixture.get("gender") != "male":
        raise ValueError("Men's International League T20 fixture required")
    if not fixture.get("match_id") or not fixture.get("venue"):
        raise ValueError("Match identity and venue required")
    xi = fixture.get("playing_xi") or {}
    if set(xi) != {"A", "B"} or any(len(xi.get(side, [])) != 11 for side in ("A", "B")):
        raise ValueError("Exactly eleven active players per side required")
    toss = fixture.get("toss") or {}
    if toss.get("decision") not in ("bat", "field"):
        raise ValueError("Toss decision must be bat or field")
    if toss.get("winner") not in xi:
        raise ValueError("Toss winner must be a participating side")
    batting_first = "A" if (toss["winner"] == "A") == (toss["decision"] == "bat") else "B"
    players = []
    for side in ("A", "B"):
        keepers = [row for row in xi[side] if row.get("wicketkeeper")]
        if len(keepers) != 1 or keepers[0].get("role") != "WK":
            raise ValueError("One designated WK wicketkeeper required per fielding side")
        for row in xi[side]:
            if not row.get("name") or not row.get("id") or not (CANONICAL_ID.fullmatch(row["id"]) or PROVIDER_ID.fullmatch(row["id"])):
                raise ValueError("Canonical or explicitly unresolved provider identity required")
            if row.get("side") != side:
                raise ValueError("Player-side mismatch")
            if row.get("role") not in ROLES or not isinstance(row.get("credits"), (int, float)) or row["credits"] <= 0:
                raise ValueError("Verified platform role and positive credit required")
            if not row.get("source"):
                raise ValueError("Player-input provenance required")
            players.append(row)
    if len({row["id"] for row in players}) != 22:
        raise ValueError("Exactly 22 distinct player identities required")
    if not fixture.get("scoring_rules", {}).get("version") or not fixture.get("scoring_rules", {}).get("source"):
        raise ValueError("Versioned scoring evidence required")
    attacks = fixture.get("bowling_attacks") or {}
    if set(attacks) != {"A", "B"} or any(len(attacks.get(side, [])) < 5 for side in ("A", "B")):
        raise ValueError("At least five declared bowlers per side required")
    for side in ("A", "B"):
        ids = {row["id"] for row in xi[side]}
        if len(set(attacks[side])) != len(attacks[side]) or not set(attacks[side]).issubset(ids):
            raise ValueError("Bowling attack must contain distinct members of its XI")
    rules = fixture.get("contest_rules") or {}
    if set(rules) != {"credit_budget", "max_per_side", "role_limits", "captain_multiplier", "vice_multiplier", "source"}:
        raise ValueError("Exact GL constraints and their source required")
    if not rules["source"] or not 1 < rules["vice_multiplier"] < rules["captain_multiplier"]:
        raise ValueError("Invalid sourced GL multipliers")
    if set(rules["role_limits"]) != set(ROLES):
        raise ValueError("All GL role bounds required")
    if fixture.get("rank_predictions_enabled") is not False:
        raise ValueError("Contest-rank predictions must remain disabled")
    return {"players": players, "batting_first": batting_first,
            "input_evidence": "CALLER_ATTESTED_NOT_INDEPENDENT_PLATFORM_VERIFIED"}


def prediction_document(fixture, *, created_at=None):
    created = created_at or datetime.now(timezone.utc).isoformat()
    if _timestamp(created) >= _timestamp(fixture["start_utc"]):
        raise ValueError("Forecast must be recorded before fixture start")
    canonical = json.dumps(fixture, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return {"schema_version": "disha.ilt20.gl.forecast.v1", "match_id": fixture["match_id"],
            "forecast_id": hashlib.sha256(canonical).hexdigest()[:32], "created_at": created,
            "fixture_sha256": hashlib.sha256(canonical).hexdigest(), "status": "PROSPECTIVE_RESEARCH_NOT_RANK_CERTIFIED"}


def archive_binding(source, model, evidence):
    """Prove both historical digest protocols cover the same ILT20 records."""
    import hashlib
    from .delivery import _documents
    records = {}
    model_digest = hashlib.sha256()
    for match_id, raw in _documents(source):
        if match_id in records and records[match_id] != raw:
            raise ValueError("Conflicting match records")
        records[match_id] = raw
    for match_id in sorted(records):
        model_digest.update(match_id.encode() + b"\0" + hashlib.sha256(records[match_id]).digest())
    seen = {match_id: hashlib.sha256(raw).hexdigest() for match_id, raw in records.items()}
    evidence_digest = hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest()
    if model_digest.hexdigest() != model["archive_sha256"] or evidence_digest != evidence["archive_sha256"]:
        raise ValueError("Model/evidence archive binding failed")
    if evidence["matches"] != len(records) or evidence["as_of"] != model["as_of"]:
        raise ValueError("Evidence scope differs from model")
    return {"model_archive_sha256": model["archive_sha256"],
            "evidence_archive_sha256": evidence["archive_sha256"], "archive_scope_match": True,
            "binding": "SAME_MATCH_SET_DISTINCT_DIGEST_PROTOCOLS", "matches": len(records)}


def validate_contest_result(result, forecast):
    """Accept actual contest evidence; never promote ownership screenshots to ranks."""
    if result.get("match_id") != forecast.get("match_id"):
        raise ValueError("Contest result must match forecast")
    if not result.get("source") or not result.get("observed_at"):
        raise ValueError("Contest-result source and timestamp required")
    if _timestamp(result["observed_at"]) <= _timestamp(forecast["created_at"]):
        raise ValueError("Contest result must follow forecast")
    teams = result.get("entries") or []
    if len(teams) < 2:
        raise ValueError("Actual opponent entries and finishing ranks required")
    if any(not isinstance(row.get("score"), (int, float)) or not isinstance(row.get("rank"), int) or row["rank"] < 1 for row in teams):
        raise ValueError("Actual entry scores and positive integer ranks required")
    return {"status": "OBSERVED_CONTEST_RESULT_NOT_AUTOMATIC_MODEL_CERTIFICATION",
            "entries": len(teams), "promotion_eligible": False}


def contest_reconciliation(forecast, result):
    """Compare a saved GL with the actual field, without enabling rank calibration."""
    import numpy as np
    checked = validate_contest_result(result, forecast)
    entries = result["entries"]
    if len({row.get("entry_id") for row in entries}) != len(entries):
        raise ValueError("Distinct actual contest entry IDs required")
    team = forecast.get("gl") or {}
    entry_id = result.get("my_entry_id")
    mine = next((row for row in entries if row.get("entry_id") == entry_id), None)
    if mine is None:
        raise ValueError("Saved GL entry must be linked to actual result")
    ranks = [row["rank"] for row in entries]
    if any(row["rank"] != 1 + sum(other["score"] > row["score"] for other in entries)
           + sum(other["score"] == row["score"] and other["entry_id"] < row["entry_id"] for other in entries)
           for row in entries):
        raise ValueError("Contest ranks must be consistent with scores and deterministic tie order")
    return {**checked, "forecast_id": forecast["forecast_id"], "entry_id": entry_id,
            "actual_score": mine["score"], "actual_rank": mine["rank"],
            "actual_percentile": float(100 * (1 - (mine["rank"] - 1) / len(entries))),
            "winning_score": max(row["score"] for row in entries),
            "field_entries": len(entries), "model_promotion_eligible": False,
            "rank_calibration_status": "ONE_OBSERVATION_NOT_CALIBRATION"}


def evaluate_prospective_forecast(forecast, *, actual_player_points, actual_at, result_source, result_score_version=None):
    from .prediction_learning import score_forecast
    if result_score_version is not None and result_score_version != forecast["fixture"]["scoring_rules"]["version"]:
        raise ValueError("Observed scoring version must match saved forecast")
    return score_forecast(forecast_id=forecast["forecast_id"], forecast_at=forecast["created_at"],
                          result_at=actual_at, player_ids=forecast["player_ids"],
                          samples=forecast["joint_samples"], actual=actual_player_points,
                          score_version=forecast["fixture"]["scoring_rules"]["version"],
                          result_score_version=result_score_version or forecast["fixture"]["scoring_rules"]["version"],
                          match_id=forecast["match_id"], result_match_id=forecast["match_id"],
                          source=result_source)