"""Frozen contest-probability artifacts and observed-leaderboard evaluation.

Pre-lock probabilities are model estimates. Post-result values are actual
arithmetic outcomes from the supplied complete leaderboard, not guarantees.
"""
from decimal import Decimal, InvalidOperation
import hashlib
import math

from .contest_outcome import entry_ids_digest, timestamp
from .research_records import canonical
from .rank_walk_forward import cutoffs as rank_cutoffs

LEGACY_BANDS = ("sole_first", "tied_first", "top_5", "top_10", "top_1_percent")
CUTOFF_BANDS = ("top_5", "top_10", "top_100", "top_003_percent", "top_1_percent")
RANK_BANDS = {
    "sole_first": lambda rank, tied, total: rank == 1 and tied == 1,
    "tied_first": lambda rank, tied, total: rank == 1 and tied > 1,
    "top_5": lambda rank, tied, total: rank <= min(5, total),
    "top_10": lambda rank, tied, total: rank <= min(10, total),
    "top_100": lambda rank, tied, total: rank <= min(100, total),
    "top_003_percent": lambda rank, tied, total: rank <= max(1, math.ceil(total * .0003)),
    "top_1_percent": lambda rank, tied, total: rank <= max(1, math.ceil(total * .01)),
}


def _probability(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Numeric rank probability required")
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Rank probability must be between zero and one")
    return float(value)


def _validate_bands(values, expected_entries, *, schema="disha.contest.probability-forecast.v2"):
    """Check the exact cumulative contract frozen by each artifact version."""
    if type(expected_entries) is not int or expected_entries < 2:
        raise ValueError("Positive contest size required")
    if not isinstance(values, dict):
        raise ValueError("All rank probabilities required")
    v2 = schema == "disha.contest.probability-forecast.v2"
    required = set(RANK_BANDS) if v2 else set(LEGACY_BANDS)
    if schema not in ("disha.contest.probability-forecast.v1", "disha.contest.probability-forecast.v2") or set(values) != required:
        raise ValueError("All rank probabilities required")
    p = {band: _probability(value) for band, value in values.items()}
    tolerance = 1e-9
    rank_one = p["sole_first"] + p["tied_first"]
    if rank_one > 1 + tolerance:
        raise ValueError("Sole and tied first probabilities exceed one")
    cutoffs = [(1, rank_one), (expected_entries, 1.0)]
    bands = CUTOFF_BANDS if v2 else ("top_5", "top_10", "top_1_percent")
    cutoffs.extend((rank_cutoffs(expected_entries)[band], p[band]) for band in bands)
    cutoffs.sort(key=lambda item: item[0])
    for (lo, a), (hi, b) in zip(cutoffs, cutoffs[1:]):
        if a > b + tolerance or (lo == hi and abs(a - b) > tolerance):
            raise ValueError("Rank probabilities contradict nested contest cutoffs")


def _validate_forecast_digest(forecast):
    raw = {key: value for key, value in forecast.items()
           if key not in ("forecast_sha256", "forecast_id")}
    digest = hashlib.sha256(canonical(raw)).hexdigest()
    if (forecast.get("schema") not in ("disha.contest.probability-forecast.v1", "disha.contest.probability-forecast.v2")
            or forecast.get("forecast_sha256") != digest
            or forecast.get("forecast_id") != digest[:32]):
        raise ValueError("Frozen forecast digest mismatch")


def _entry_probability(report, band):
    estimate = report["rank_estimate"]
    if band == "sole_first":
        return _probability(estimate["sole_rank_one_probability"])
    if band == "tied_first":
        return _probability(estimate["tied_first_probability"])
    if band == "top_5":
        return _probability(estimate["top_5_probability"])
    values = estimate.get("probabilities", {}).get(band)
    return None if values is None else _probability(values["probability"])


def supports_forecast(team, mode):
    """Whether a saved team has every rank band needed for evaluation."""
    report = team.get("report", {})
    if mode == "OBSERVED_CONTEST_FIELD":
        estimate = report.get("rank_estimate", {})
        return (isinstance(estimate, dict)
                and all(key in estimate for key in ("sole_rank_one_probability", "tied_first_probability", "top_5_probability"))
                and all(key in estimate.get("probabilities", {}) for key in ("top_10", "top_1_percent")))
    modeled = report.get("modeled_rank_estimate", {})
    return isinstance(modeled, dict) and all(key in modeled for key in (
        "sole_rank_one_frequency", "tied_rank_one_frequency", "top_5_frequency",
        "top_10_frequency", "top_1_percent_frequency"))


def forecast_artifact(team, analysis, *, mode, contest_lock_at, expected_entries):
    """Freeze one exact lineup and rank-band probability set before lock."""
    if mode == "OBSERVED_CONTEST_FIELD":
        field = team.get("request", {}).get("contest_field_evidence", {})
        if not field.get("target_entry_id"):
            digest = hashlib.sha256(canonical({
                "match_id": team["match_id"], "team_record_id": team["record_id"],
                "recorded_at": team["recorded_at"]})).hexdigest()
            return {
                "schema": "disha.contest.probability-forecast.v1",
                "status": "UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION",
                "forecast_sha256": digest,
                "forecast_id": digest[:32],
                "match_id": team["match_id"],
                "actual_contest_rank_calibrated": False,
                "guaranteed_win": False,
            }
    if mode not in ("MODELED_CONTEST", "OBSERVED_CONTEST_FIELD"):
        raise ValueError("Unknown contest forecast mode")
    if (team.get("kind") != "team" or analysis.get("kind") != "analysis"
            or team.get("forecast_id") != analysis.get("record_id")
            or team.get("match_id") != analysis.get("match_id")
            or type(expected_entries) is not int or expected_entries < 2):
        raise ValueError("Matching saved analysis/team and positive contest size required")
    if not timestamp(analysis["recorded_at"]) <= timestamp(team["recorded_at"]) < timestamp(contest_lock_at):
        raise ValueError("Forecast must be frozen before contest lock")
    report = team["report"]
    players = report.get("players", [])
    ids = [p.get("id") for p in players]
    if (len(ids) != 11 or len(set(ids)) != 11
            or report.get("captain") not in ids or report.get("vice_captain") not in ids
            or report["captain"] == report["vice_captain"]):
        raise ValueError("Frozen XI with distinct captain and vice-captain required")
    probabilities = {}
    if mode == "MODELED_CONTEST":
        modeled = report.get("modeled_rank_estimate")
        if (not isinstance(modeled, dict) or modeled.get("status") != "MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED"
                or modeled.get("scenario_partition") != "AUDIT_ONLY"
                or modeled.get("selection_and_audit_fields_independent") is not True
                or modeled.get("contest_spots") != expected_entries
                or modeled.get("generated_opponent_entries") != expected_entries - 1):
            raise ValueError("Matching independently generated contest field required")
        for band in LEGACY_BANDS:
            key = {"sole_first": "sole_rank_one_frequency",
                   "tied_first": "tied_rank_one_frequency"}.get(band, band + "_frequency")
            probabilities[band] = _probability(modeled[key])
        for band in set(RANK_BANDS) - set(LEGACY_BANDS):
            key = band + "_frequency"
            if key in modeled:
                probabilities[band] = _probability(modeled[key])
        status = "MODELED_CONTEST_PROBABILITY_NOT_OBSERVED_OR_CALIBRATED"
    else:
        estimate = report.get("rank_estimate")
        if (not isinstance(estimate, dict) or estimate.get("scenario_partition") != "AUDIT_ONLY"
                or estimate.get("expected_entries") != expected_entries
                or estimate.get("field_coverage") != "CALLER_ATTESTED_COUNT_MATCH"):
            raise ValueError("Matching observed pre-lock contest field required")
        for band in LEGACY_BANDS:
            probabilities[band] = _entry_probability(report, band)
        for band in set(RANK_BANDS) - set(LEGACY_BANDS):
            if band in estimate.get("probabilities", {}):
                probabilities[band] = _entry_probability(report, band)
        status = "CONDITIONAL_OBSERVED_FIELD_PROBABILITY_NOT_HISTORICALLY_CALIBRATED"
    schema = "disha.contest.probability-forecast.v2" if set(probabilities) == set(RANK_BANDS) else "disha.contest.probability-forecast.v1"
    _validate_bands(probabilities, expected_entries, schema=schema)
    if mode == "OBSERVED_CONTEST_FIELD":
        field = team["request"].get("contest_field_evidence", {})
        target = field.get("target_entry_id")
        if not isinstance(target, str) or not target:
            raise ValueError("Stored observed-field target entry required")
        field_ids = field.get("entry_ids_sha256")
        if not isinstance(field_ids, str) or len(field_ids) != 64:
            raise ValueError("Stored observed-field entry digest required")
    else:
        target = None
        field_ids = None
    raw = {
        "schema": schema,
        "status": status,
        "target_entry_id": target,
        "entry_ids_sha256": field_ids,
        "match_id": team["match_id"],
        "team_record_id": team["record_id"],
        "analysis_record_id": analysis["record_id"],
        "forecast_recorded_at": team["recorded_at"],
        "contest_lock_at": contest_lock_at,
        "expected_entries": expected_entries,
        "mode": mode,
        "lineup": {"player_ids": ids, "captain_id": report["captain"], "vice_captain_id": report["vice_captain"]},
        "probabilities": probabilities,
        "unsupported_bands": sorted(set(RANK_BANDS) - set(probabilities)),
        "objective_cutoffs": {("sole_first" if band == "rank_1" else band): cutoff
                              for band, cutoff in rank_cutoffs(expected_entries).items()},
        "probability_scope": "MODEL_ESTIMATE_NOT_GUARANTEED_FUTURE_RESULT",
        "actual_contest_rank_calibrated": False,
        "guaranteed_win": False,
    }
    if team.get("request", {}).get("contest_id"):
        raw.update(platform="Hero11", contest_id=team["request"]["contest_id"])
    raw["forecast_sha256"] = hashlib.sha256(canonical(raw)).hexdigest()
    raw["forecast_id"] = raw["forecast_sha256"][:32]
    return raw


def _actual_rank(entries, target_entry_id):
    scores = {}
    for row in entries:
        if not isinstance(row, dict) or set(row) != {"entry_id", "actual_points"}:
            raise ValueError("Exact completed leaderboard rows required")
        entry_id = row["entry_id"]
        if not isinstance(entry_id, str) or not entry_id or entry_id in scores:
            raise ValueError("Distinct completed entry identities required")
        try:
            score = Decimal(str(row["actual_points"]))
        except InvalidOperation as exc:
            raise ValueError("Invalid actual points") from exc
        if not score.is_finite():
            raise ValueError("Nonfinite actual points")
        scores[entry_id] = score
    if target_entry_id not in scores:
        raise ValueError("Saved entry is missing from the completed leaderboard")
    target = scores[target_entry_id]
    return 1 + sum(value > target for value in scores.values()), sum(value == target for value in scores.values()), target


def evaluate_forecast(forecast, *, result_at, result_source, target_entry_id, entries, contest_lock_at=None):
    """Compare a frozen rank forecast with the actual completed leaderboard."""
    if forecast["status"] == "UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION":
        return {
            "schema": "disha.contest.probability-evaluation.v1",
            "status": "UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION",
            "forecast_sha256": forecast["forecast_sha256"],
            "match_id": forecast["match_id"],
            "metrics": None,
            "actual_contest_rank_calibrated": False,
            "guaranteed_future_rank_one": False,
        }
    _validate_forecast_digest(forecast)
    if (contest_lock_at is not None
            and timestamp(contest_lock_at) != timestamp(forecast["contest_lock_at"])):
        raise ValueError("Completed contest lock does not match frozen forecast lock")
    if not isinstance(result_source, str) or not result_source.strip():
        raise ValueError("Actual completed leaderboard source required")
    expected = forecast["expected_entries"]
    _validate_bands(forecast["probabilities"], expected, schema=forecast["schema"])
    if not isinstance(entries, list) or len(entries) != expected:
        raise ValueError("Complete leaderboard with the exact forecast entry count required")
    if not timestamp(forecast["contest_lock_at"]) < timestamp(result_at):
        raise ValueError("Completed result must follow contest lock")
    if forecast.get("target_entry_id") is not None:
        if target_entry_id != forecast["target_entry_id"]:
            raise ValueError("Completed target entry does not match frozen observed field")
        actual_digest = entry_ids_digest(row["entry_id"] for row in entries)
        if actual_digest != forecast["entry_ids_sha256"]:
            raise ValueError("Completed entry identities do not match frozen observed field")
    rank, tied, score = _actual_rank(entries, target_entry_id)
    outcomes = {band: test(rank, tied, expected) for band, test in RANK_BANDS.items()}
    metrics = {}
    for band, actual in outcomes.items():
        p = forecast["probabilities"].get(band)
        if p is None:
            metrics[band] = {"predicted_probability": None, "actual": bool(actual), "brier": None, "log_loss": None}
        else:
            metrics[band] = {"predicted_probability": p, "actual": bool(actual),
                             "brier": (p - int(actual)) ** 2,
                             "log_loss": -math.log(max(p if actual else 1 - p, 1e-15))}
    return {
        "schema": "disha.contest.probability-evaluation.v1",
        "status": "COMPLETE_ACTUAL_LEADERBOARD_RECONCILED",
        "forecast_sha256": forecast["forecast_sha256"],
        "match_id": forecast["match_id"],
        "target_entry_id": target_entry_id,
        "result_at": result_at,
        "result_source": result_source,
        "actual_points": str(score),
        "actual_rank": rank,
        "tied_entries": tied,
        "sole_rank_one": rank == 1 and tied == 1,
        "tied_rank_one": rank == 1 and tied > 1,
        "expected_entries": expected,
        "actual_outcomes": outcomes,
        "metrics": metrics,
        "scope": "ONE_CALLER_ATTESTED_CONTEST_NOT_COHORT_CALIBRATION",
        "actual_contest_rank_calibrated": False,
        "guaranteed_future_rank_one": False,
    }
