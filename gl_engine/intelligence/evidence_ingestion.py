"""Versioned fantasy evidence intake with provenance and pre-lock validation.

Observed platform evidence, reconstructed scorecard values, and caller
attestations are separate evidence classes. None implies independent source
verification, calibrated ownership, contest profitability, or a future rank.
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from ..official_scoring import RULE_VERSION, SOURCE_URL
from .research_records import canonical

SCHEMA = "disha.fantasy-evidence-envelope.v1"
KINDS = ("PLATFORM_OBSERVED", "RECONSTRUCTED_SCORECARD", "CALLER_ATTESTED")
MATCH_ID = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
PLAYER_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
HEX = re.compile(r"^[0-9a-f]{64}$")
FIELDS = (
    "actual_fantasy_points", "credits", "selection_pct", "captain_pct",
    "vice_captain_pct", "contest_size", "leaderboard", "opponent_compositions",
    "prize_distribution", "historical_results", "confirmed_xi", "toss",
    "roles_eligibility", "scoring_rules",
)


def _text(value: Any, field: str, maximum: int = 2048) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"Valid {field} required")
    return value.strip()


def _time(value: Any, field: str) -> dt.datetime:
    if not isinstance(value, str):
        raise ValueError(f"Timezone-aware {field} required")
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"Timezone-aware {field} required")
    return parsed.astimezone(dt.timezone.utc)


def _number(value: Any, field: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"Numeric {field} required")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Numeric {field} required") from exc
    if not result.is_finite() or not low <= result <= high:
        raise ValueError(f"{field} outside permitted range")
    return float(result)


def source_snapshot(*, source_url: str, raw: bytes, retrieved_at: str,
                    content_type: str = "text/html", license_note: str) -> dict:
    """Create a bounded immutable source receipt; never fetch an arbitrary URL."""
    if not source_url.startswith("https://"):
        raise ValueError("HTTPS evidence source required")
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= 10_000_000:
        raise ValueError("Source snapshot must contain 1-10000000 bytes")
    _time(retrieved_at, "retrieval timestamp")
    return {
        "source_url": source_url, "content_type": _text(content_type, "content type", 100),
        "retrieved_at": retrieved_at, "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "license_note": _text(license_note, "source license/permission note"),
    }


def _player(row: Any) -> dict:
    if not isinstance(row, dict) or not PLAYER_ID.fullmatch(str(row.get("player_id", ""))):
        raise ValueError("Canonical player ID required")
    result = {"player_id": row["player_id"]}
    for key in ("actual_fantasy_points", "credits"):
        if key in row and row[key] is not None:
            result[key] = _number(row[key], key, -10000 if key == "actual_fantasy_points" else 0.01, 100000 if key == "actual_fantasy_points" else 500)
    for key in ("selection_pct", "captain_pct", "vice_captain_pct"):
        if key in row and row[key] is not None:
            result[key] = _number(row[key], key, 0, 100)
    for key in ("role", "eligibility"):
        if key in row and row[key] is not None:
            result[key] = _text(row[key], key, 100)
    return result


def _event(value: Any, field: str) -> Any:
    if isinstance(value, dict):
        result = copy.deepcopy(value)
        for key in ("observed_at", "source_url"):
            if key in result:
                _text(result[key], key)
        if "observed_at" in result:
            _time(result["observed_at"], "observation timestamp")
        return result
    return _text(value, field)


def validate_envelope(document: Any) -> dict:
    if not isinstance(document, dict):
        raise ValueError("Evidence envelope must be an object")
    required = {"schema", "kind", "match_id", "platform", "observed_at", "source", "players"}
    if set(document) != required:
        raise ValueError("Exact evidence envelope fields required")
    if document["schema"] != SCHEMA or document["kind"] not in KINDS:
        raise ValueError("Unsupported evidence schema or kind")
    if not MATCH_ID.fullmatch(document["match_id"]):
        raise ValueError("Invalid match ID")
    _text(document["platform"], "platform", 100)
    _time(document["observed_at"], "observation timestamp")
    source = document["source"]
    if not isinstance(source, dict) or set(source) != {"source_url", "content_type", "retrieved_at", "bytes", "sha256", "license_note"}:
        raise ValueError("Immutable source receipt required")
    _text(source["source_url"], "source URL")
    _text(source["content_type"], "content type", 100)
    _time(source["retrieved_at"], "retrieval timestamp")
    if type(source["bytes"]) is not int or not 1 <= source["bytes"] <= 10_000_000 or not HEX.fullmatch(source["sha256"]):
        raise ValueError("Invalid source checksum")
    _text(source["license_note"], "license/permission note")
    if not isinstance(document["players"], list) or not document["players"]:
        raise ValueError("At least one player evidence row required")
    players = [_player(row) for row in document["players"]]
    if len({p["player_id"] for p in players}) != len(players):
        raise ValueError("Duplicate canonical player ID")
    return {**copy.deepcopy(document), "players": players}


def validate_pre_lock(document: Any, *, contest_lock_at: str) -> dict:
    """Require all evidence to be frozen before the exact contest lock."""
    result = validate_envelope(document)
    lock = _time(contest_lock_at, "contest lock")
    if _time(result["observed_at"], "observation") >= lock or _time(result["source"]["retrieved_at"], "retrieval") >= lock:
        raise ValueError("Pre-lock evidence must precede contest lock")
    if "contest_lock_at" in result and result["contest_lock_at"] != contest_lock_at:
        raise ValueError("Contest lock identity mismatch")
    return {**result, "contest_lock_at": contest_lock_at}


def missing_fields(document: Any) -> dict:
    """Report missing evidence explicitly instead of substituting zeros."""
    result = validate_envelope(document)
    players = result["players"]
    report = {field: [] for field in FIELDS}
    for field in FIELDS:
        if field in result:
            continue
        if field in ("actual_fantasy_points", "credits", "selection_pct", "captain_pct", "vice_captain_pct"):
            missing = [p["player_id"] for p in players if field not in p]
            if missing:
                report[field] = missing
        elif field == "confirmed_xi":
            if len(players) != 22 or any("eligibility" not in p for p in players):
                report[field] = ["exact 22-player eligibility evidence unavailable"]
        elif field == "toss":
            report[field] = ["toss evidence unavailable"]
        elif field == "roles_eligibility":
            if any("role" not in p or "eligibility" not in p for p in players):
                report[field] = [p["player_id"] for p in players if "role" not in p or "eligibility" not in p]
        elif field == "scoring_rules":
            report[field] = ["dated scoring-rule version unavailable"]
        else:
            report[field] = ["evidence unavailable"]
    return {"status": "COMPLETE" if not any(report.values()) else "MISSING_EVIDENCE",
            "missing": {k: v for k, v in report.items() if v},
            "training_eligibility": {
                "fantasy_points_calibration": not report["actual_fantasy_points"],
                "ownership_calibration": not report["selection_pct"],
                "captain_ownership_calibration": not report["captain_pct"],
                "vice_captain_ownership_calibration": not report["vice_captain_pct"],
                "contest_rank_calibration": not any(report[k] for k in ("contest_size", "leaderboard", "opponent_compositions", "historical_results")),
                "profitability_evaluation": not any(report[k] for k in ("contest_size", "prize_distribution", "historical_results")),
            }}


def persisted_record(document: Any) -> dict:
    """Content-addressed evidence record, excluding no source provenance."""
    result = validate_envelope(document)
    raw = canonical(result)
    return {"schema": SCHEMA, "evidence_id": hashlib.sha256(raw).hexdigest(),
            "payload": result, "payload_sha256": hashlib.sha256(raw).hexdigest(),
            "official_platform_points_observed": result["kind"] == "PLATFORM_OBSERVED",
            "reconstructed_not_official_points": result["kind"] == "RECONSTRUCTED_SCORECARD",
            "caller_attested_not_independently_verified": result["kind"] == "CALLER_ATTESTED"}


def scoring_profile(match_format: str) -> dict:
    """Return the reviewed dated rule identity, not a historical contest snapshot."""
    if match_format not in ("T20", "ODI"):
        raise ValueError("Only reviewed T20/ODI scoring profiles are supported")
    return {"rule_version": RULE_VERSION, "format": match_format,
            "source": SOURCE_URL, "reviewed_on": "2026-12-03",
            "captain_multiplier": 2.0, "vice_captain_multiplier": 1.5,
            "reconstructed_points_are_not_official_contest_points": True}
