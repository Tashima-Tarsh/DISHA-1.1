"""Generalized post-match residual learning with strict chronology and identity.

Observed outcomes may calibrate future residual models only after they are
paired with an immutable pre-lock forecast. They are never pre-match features.
"""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math

from .contest_outcome import timestamp
from .postmatch_audit import audit_snapshot

COMPONENT_FIELDS = ("bat_balls", "bowl_legal_balls", "runs", "wickets", "fielding_points")
PAIRED = "PAIRED_CALLER_ATTESTED_PRE_LOCK_FORECAST"


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def record_digest(record):
    raw = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def _identity(evidence, match_id, contest_lock_at, result_at):
    for key, supplied in (("match_id", match_id), ("contest_lock_at", contest_lock_at), ("result_at", result_at)):
        recorded = evidence.get(key)
        if supplied is not None and recorded is not None:
            equal = supplied == recorded if key == "match_id" else timestamp(supplied) == timestamp(recorded)
            if not equal:
                raise ValueError("Conflicting evidence identity: " + key)
    resolved = {
        "match_id": match_id or evidence.get("match_id"),
        "contest_lock_at": contest_lock_at or evidence.get("contest_lock_at"),
        "result_at": result_at or evidence.get("result_at"),
    }
    missing = [key for key, value in resolved.items() if not value]
    if not missing and not timestamp(resolved["contest_lock_at"]) < timestamp(resolved["result_at"]):
        raise ValueError("Contest lock must precede completed result")
    return resolved, missing


def _component_map(value, roster_ids, label):
    if value is None:
        return {}
    if isinstance(value, dict) and "performances" in value:
        value = value["performances"]
    if not isinstance(value, dict) or not set(value) <= set(roster_ids):
        raise ValueError(label + " player IDs must match the observed roster")
    for pid, components in value.items():
        if not isinstance(components, dict):
            raise ValueError(label + " components must be objects")
        for key, number in components.items():
            if key in COMPONENT_FIELDS and (isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number)):
                raise ValueError(label + " component must be numeric")
    return value


def _component_residuals(forecast, actual, roster, role_by_id):
    predicted = _component_map(forecast.get("player_components"), roster, "Forecast")
    observed = _component_map(actual, roster, "Actual")
    if not predicted and not observed:
        return {"status": "INSUFFICIENT_COMPONENT_EVIDENCE", "missing": [
            "forecast player_components", "actual player component performances"
        ], "players": []}
    rows = []
    for pid in sorted(set(predicted) & set(observed)):
        residual = {"id": pid, "role": role_by_id.get(pid)}
        for field in COMPONENT_FIELDS:
            if field in predicted[pid] and field in observed[pid]:
                residual[field + "_prediction_minus_actual"] = (
                    predicted[pid][field] - observed[pid][field]
                )
        if len(residual) > 2:
            rows.append(residual)
    status = "PAIRED_COMPONENT_RESIDUALS" if rows else "INSUFFICIENT_OVERLAPPING_COMPONENTS"
    return {
        "status": status,
        "fields": list(COMPONENT_FIELDS),
        "paired_players": len(rows),
        "missing_actual_players": sorted(set(predicted) - set(observed)),
        "missing_forecast_players": sorted(set(observed) - set(predicted)),
        "players": rows,
    }


def build_learning_record(evidence, reference_id, *, frozen_forecast=None,
                          actual_performances=None, match_id=None,
                          contest_lock_at=None, result_at=None, observed_at=None):
    """Reconcile one completed match and produce a non-leaking learning record."""
    identity, missing_identity = _identity(
        evidence, match_id, contest_lock_at, result_at
    )
    observed_at = observed_at or _utc_now()
    observation_time = timestamp(observed_at)
    if identity["result_at"] and observation_time < timestamp(identity["result_at"]):
        raise ValueError("Observation cannot precede completed result")
    normalized = dict(evidence)
    normalized.update({key: value for key, value in identity.items() if value})
    roster = [p.get("player_id", p.get("name_as_shown")) for p in evidence["players"]]
    actual = _component_map(actual_performances, roster, "Actual")
    if not actual:
        actual = _component_map({
            p.get("player_id", p.get("name_as_shown")): p["actual_components"]
            for p in evidence["players"] if p.get("actual_components") is not None
        }, roster, "Actual")

    if frozen_forecast is not None and not missing_identity:
        audit = audit_snapshot(normalized, reference_id, frozen_forecast=frozen_forecast)
    else:
        audit = audit_snapshot(normalized, reference_id)
        if frozen_forecast is not None:
            audit["forecast_error"] = {
                "status": "BLOCKED_MISSING_MATCH_IDENTITY_OR_CHRONOLOGY",
                "missing": missing_identity,
            }
    paired = audit["forecast_error"].get("status") == PAIRED
    residuals = audit["forecast_error"].get("players", []) if paired else []
    role_by_id = {p.get("player_id", p.get("name_as_shown")): p.get("platform_role")
                  for p in evidence["players"]}
    components = (_component_residuals(frozen_forecast, actual, roster, role_by_id)
                  if frozen_forecast is not None else
                  {"status": "NO_FROZEN_FORECAST", "players": []})

    selected = {pid for row in evidence["lineups"] for pid in row["players"]}
    observed = {p.get("player_id", p.get("name_as_shown")): p["post_match_unmultiplied_points"]
                for p in evidence["players"]
                if p.get("post_match_unmultiplied_points") is not None}
    missed = [{"id": pid, "actual": observed[pid]}
              for pid in sorted(set(observed) - selected,
                                key=lambda pid: (-float(observed[pid]), pid))]
    missed_by_lineup = {name: comparison["reference_only_players"]
                        for name, comparison in audit["comparisons"].items()}
    reasons = []
    if missing_identity:
        reasons.append("Missing match identity/chronology: " + ", ".join(missing_identity))
    if frozen_forecast is None:
        reasons.append("No immutable pre-lock forecast supplied")
    elif not paired:
        reasons.append("Forecast is not an eligible pre-lock paired forecast")
    if not residuals:
        reasons.append("No player-level prediction residuals")
    eligible = not reasons
    record = {
        "schema": "disha.postmatch.learning.v1",
        "observed_at": observed_at,
        **identity,
        "reference_id": reference_id,
        "evidence_sha256": hashlib.sha256(
            json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "forecast_id": frozen_forecast.get("forecast_id") if frozen_forecast else None,
        "forecast_source_revision": frozen_forecast.get("source_revision") if frozen_forecast else None,
        "forecast_sha256": record_digest(frozen_forecast) if frozen_forecast else None,
        "match_identity_status": "CALLER_SUPPLIED" if not missing_identity else "MISSING",
        "source_independently_verified": False,
        "error_decomposition": audit["comparisons"],
        "missed_selections": missed,
        "missed_selections_by_lineup": missed_by_lineup,
        "forecast_error": audit["forecast_error"],
        "player_residuals": residuals,
        "component_diagnostics": components,
        "lineup_points": audit["lineup_points"],
        "training_eligibility": {
            "eligible": eligible,
            "status": "ELIGIBLE_POST_MATCH_RESIDUAL_CALIBRATION" if eligible else "NOT_ELIGIBLE",
            "reasons": reasons,
            "scope": "Residual calibration only; actual outcomes are never pre-match features.",
        },
        "eligible_as_pre_match_feature": False,
        "rank_calibration_status": "NOT_ESTABLISHED_BY_LINEUP_SCORE_COMPARISON",
    }
    record["record_sha256"] = record_digest(record)
    return record


def _eligible_records(records, *, fit_before=None):
    cutoff = timestamp(fit_before) if fit_before is not None else None
    seen = {}
    for record in records:
        if record.get("schema") != "disha.postmatch.learning.v1":
            raise ValueError("Unknown learning record schema")
        digest = record.get("record_sha256")
        if digest != record_digest({k: v for k, v in record.items() if k != "record_sha256"}):
            raise ValueError("Learning record digest mismatch")
        if record.get("eligible_as_pre_match_feature") is not False:
            raise ValueError("Outcome data cannot become a pre-match feature")
        if record["training_eligibility"]["eligible"] is not True:
            continue
        if (record["forecast_error"].get("status") != PAIRED
                or not record.get("match_id") or not record.get("forecast_id")
                or not record.get("forecast_source_revision")
                or not timestamp(record["contest_lock_at"]) < timestamp(record["result_at"])
                <= timestamp(record["observed_at"])):
            raise ValueError("Invalid residual learning identity or chronology")
        if cutoff is not None and timestamp(record["observed_at"]) >= cutoff:
            continue
        key = (record["match_id"], record["forecast_id"])
        if key in seen:
            if seen[key] != digest:
                raise ValueError("Conflicting learning records for the same frozen forecast")
            continue
        seen[key] = digest
        yield record


def training_observations(records):
    """Export only qualifying records for a later residual-calibration cycle."""
    rows = []
    for record in _eligible_records(records):
        rows.append({
            "schema": "disha.postmatch.training-observation.v1",
            "match_id": record["match_id"],
            "contest_lock_at": record["contest_lock_at"],
            "result_at": record["result_at"],
            "observed_at": record["observed_at"],
            "forecast_id": record["forecast_id"],
            "source_revision": record["forecast_source_revision"],
            "record_sha256": record["record_sha256"],
            "player_residuals": record["player_residuals"],
            "component_residuals": record["component_diagnostics"],
            "target_scope": "POST_MATCH_RESIDUALS_ONLY_NOT_PRE_MATCH_FEATURES",
        })
    return rows


def fit_residual_calibration(records, *, fit_before=None):
    """Fit a small role-level residual correction from qualifying history only."""
    eligible = list(_eligible_records(records, fit_before=fit_before))
    values = defaultdict(list)
    component_values = defaultdict(list)
    for record in eligible:
        for row in record["player_residuals"]:
            values[row.get("role") or "UNKNOWN"].append(row["prediction_minus_actual"])
        for row in record["component_diagnostics"].get("players", []):
            role = row.get("role") or "UNKNOWN"
            for field in COMPONENT_FIELDS:
                key = field + "_prediction_minus_actual"
                if key in row:
                    component_values[(role, field)].append(row[key])
    component_bias = {}
    for (role, field), observations in sorted(component_values.items()):
        component_bias.setdefault(role, {})[field] = sum(observations) / len(observations)
    return {
        "schema": "disha.postmatch.residual-calibration.v1",
        "status": "FIT_RESEARCH_ONLY" if eligible else "INSUFFICIENT_QUALIFYING_OBSERVATIONS",
        "fit_before": fit_before,
        "matches": len({r["match_id"] for r in eligible}),
        "player_residuals": sum(len(v) for v in values.values()),
        "residual_bias_by_role": {role: sum(v) / len(v) for role, v in sorted(values.items())},
        "component_bias_by_role": component_bias,
        "correction": "adjusted_prediction = prediction - residual_bias_by_role[role]; component residuals are diagnostic targets",
        "source_record_sha256": [r["record_sha256"] for r in eligible],
        "active_production_binding": False,
        "eligible_as_pre_match_feature": False,
    }

