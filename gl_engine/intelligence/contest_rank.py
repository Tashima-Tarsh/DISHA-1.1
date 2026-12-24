"""Evidence-bound empirical contest rank estimates and calibration.

Opponent entries and prediction sources are supplied observations, never inferred.
Joint scenario rows are match realizations; opponent lineups are separate field
entries evaluated against the same realization. A complete observed leaderboard
is still required for actual ranks and calibration.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation
import math

import numpy as np

from .rank_walk_forward import cutoffs as rank_cutoffs


def _points(value):
    if isinstance(value, bool):
        raise ValueError("Invalid fantasy points")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid fantasy points") from exc
    if not result.is_finite():
        raise ValueError("Nonfinite fantasy points")
    return float(result)


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timezone-aware timestamp required")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timezone-aware timestamp required")
    return result


def lineup_weights(player_ids, captain_id, vice_captain_id, ids, rules):
    required = {"source", "captain_multiplier", "vice_multiplier"}
    if (not isinstance(rules, dict) or set(rules) != required
            or not isinstance(rules["source"], str) or not rules["source"].strip()):
        raise ValueError("Sourced captain/vice-captain multipliers required")
    if (not isinstance(player_ids,list) or len(player_ids) != 11 or any(not isinstance(p,str) or not p for p in player_ids) or len(set(player_ids)) != 11):
        raise ValueError("Exactly eleven distinct lineup players required")
    if len(set(ids)) != len(ids) or not set(player_ids) <= set(ids):
        raise ValueError("Lineup identities must match joint samples")
    if captain_id not in player_ids or vice_captain_id not in player_ids or captain_id == vice_captain_id:
        raise ValueError("Distinct captain and vice-captain must belong to lineup")
    if type(rules["captain_multiplier"]) not in (int, float) or type(rules["vice_multiplier"]) not in (int, float):
        raise ValueError("Numeric captain/vice-captain multipliers required")
    captain, vice = float(rules["captain_multiplier"]), float(rules["vice_multiplier"])
    if not math.isfinite(captain + vice) or not 1 <= vice < captain <= 5:
        raise ValueError("Invalid captain/vice-captain multipliers")
    weights = np.zeros(len(ids))
    for i, pid in enumerate(ids):
        weights[i] = (captain if pid == captain_id else vice if pid == vice_captain_id
                      else 1 if pid in player_ids else 0)
    return weights


def estimate_rank(samples, player_ids, entries, *, captain_multiplier=2, vice_multiplier=1.5,
                  forecast_cutoff=None, field_observed_at=None, source=None, expected_entries=None,
                  minimum_scenarios=24, pool=None, platform_rules=None):
    """Estimate rank from a saved joint matrix and complete opponent entries.

    This is conditional Monte Carlo evidence, not historical calibration or a
    guarantee. The saved report supplies source and forecast_cutoff in production.
    """
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Timestamped contest-field evidence source required")
    before = _timestamp(forecast_cutoff)
    observed = _timestamp(field_observed_at)
    if observed >= before:
        raise ValueError("Opponent field evidence must precede the forecast cutoff")
    if type(minimum_scenarios) is not int or not 8 <= minimum_scenarios <= 24:
        raise ValueError("Invalid minimum scenario count")
    x = np.asarray(samples, dtype=float)
    if x.ndim != 2 or len(x) < minimum_scenarios or len(player_ids) != x.shape[1] or len(set(player_ids)) != len(player_ids):
        raise ValueError("Aligned finite joint player-score samples required")
    if not np.isfinite(x).all() or not isinstance(entries, list) or not entries:
        raise ValueError("Complete opponent lineup entries required")
    if expected_entries is not None and (type(expected_entries) is not int or expected_entries < 2 or len(entries) != expected_entries):
        raise ValueError("Supplied field must match expected contest entry count")
    rules = {"source": source, "captain_multiplier": captain_multiplier, "vice_multiplier": vice_multiplier}
    # Opponents must obey platform legality, not the user's exclusive credit
    # target/ownership caps. The runtime validates the platform rules first.
    if (pool is None) != (platform_rules is None):
        raise ValueError("Pool and platform rules required together")
    if pool is not None:
        from .lineup_research import credit_units, ROLES
        by={p["id"]:p for p in pool}
        if set(by)!=set(player_ids) or len(by)!=len(pool):
            raise ValueError("Contest legality pool must match score columns")
        credits={p:credit_units(row["credits"]) for p,row in by.items()}
        budget=credit_units(platform_rules["credit_budget"])
        caps=platform_rules["role_limits"]; max_side=platform_rules["max_per_side"]
        def validate_legal(entry):
            ids=entry["player_ids"]
            if not isinstance(ids,list) or len(ids)!=11 or any(not isinstance(p,str) or p not in by for p in ids) or len(set(ids))!=11:
                raise ValueError("Invalid observed contest lineup identities")
            if any(by[p]["eligible"] is not True for p in ids):
                raise ValueError("Observed contest lineup contains ineligible player")
            if sum(credits[p] for p in ids)>budget:
                raise ValueError("Observed contest lineup exceeds platform credit budget")
            if any(sum(by[p]["side"]==s for p in ids)>max_side for s in ("A","B")):
                raise ValueError("Observed contest lineup violates platform side limit")
            if any(not caps[role][0]<=sum(by[p]["role"]==role for p in ids)<=caps[role][1] for role in ROLES):
                raise ValueError("Observed contest lineup violates platform role limits")
    else:
        def validate_legal(entry):
            return None
    # Locate the target and validate entries without allocating scenarios x field.
    entry_ids = set()
    mine = None
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"entry_id", "player_ids", "captain_id", "vice_captain_id", "mine", "observed_at"}:
            raise ValueError("Exact opponent lineup evidence required")
        entry_id = entry["entry_id"]
        if not isinstance(entry_id, str) or not entry_id or entry_id in entry_ids:
            raise ValueError("Distinct contest entry IDs required")
        entry_ids.add(entry_id)
        if _timestamp(entry["observed_at"]) > observed:
            raise ValueError("Entry observation must not be later than the field snapshot")
        validate_legal(entry)
        if type(entry["mine"]) is not bool:
            raise ValueError("Explicit target-entry marker required")
        if entry["mine"]:
            if mine is not None:
                raise ValueError("Exactly one target entry required")
            mine = x @ lineup_weights(entry["player_ids"], entry["captain_id"], entry["vice_captain_id"], player_ids, rules)
    if mine is None or len(entries) < 2:
        raise ValueError("One target entry and at least one opponent entry required")
    higher = np.zeros(len(x), dtype=np.int64)
    equal = np.zeros(len(x), dtype=np.int64)
    # Bound memory even for large observed fields; never materialize the full matrix.
    block_size = max(1, min(2048, 1_000_000 // len(x)))
    block = []
    def accumulate():
        differences = x @ np.asarray(block).T - mine[:, None]
        higher[:] += (differences > 0).sum(axis=1)
        equal[:] += (differences == 0).sum(axis=1)
        block.clear()
    for entry in entries:
        if entry["mine"]:
            continue
        block.append(lineup_weights(entry["player_ids"], entry["captain_id"], entry["vice_captain_id"], player_ids, rules))
        if len(block) == block_size:
            accumulate()
    if block:
        accumulate()
    total = len(entries)
    cutoffs = rank_cutoffs(total)
    counts = {
        "sole_first": int(np.count_nonzero((higher == 0) & (equal == 0))),
        "top_including_ties": int(np.count_nonzero(higher == 0)),
        "tied_at_first": int(np.count_nonzero((higher == 0) & (equal > 0))),
        **{name: int(np.count_nonzero(1 + higher <= cutoff))
           for name, cutoff in cutoffs.items() if name != "rank_1"},
    }
    probabilities = {k: {"count": count, "probability": count / len(x), "mcse": math.sqrt((count / len(x)) * (1 - count / len(x)) / len(x))}
                     for k, count in counts.items()}
    return {
        "schema_version": "disha.contest.empirical-rank.v1",
        "status": "CONDITIONAL_EMPIRICAL_RANK_NOT_HISTORICALLY_CALIBRATED",
        "probability_scope": "SUPPLIED_OPPONENT_LINEUPS_TIMES_SAVED_JOINT_MATCH_SCENARIOS",
        "scenarios": len(x), "opponent_entries": total - 1,
        "platform_lineups_validated":pool is not None,
        "expected_entries": expected_entries,
        "field_coverage": "CALLER_ATTESTED_COUNT_MATCH" if expected_entries is not None else "SUPPLIED_SUBSET_COMPLETENESS_UNKNOWN",
        "probabilities": probabilities,
        "objective_cutoffs": cutoffs,
        "rank_1_including_ties_probability": probabilities["top_including_ties"]["probability"],
        "sole_rank_one_probability": probabilities["sole_first"]["probability"],
        "tied_first_probability": probabilities["tied_at_first"]["probability"],
        "top_including_ties_probability": probabilities["top_including_ties"]["probability"],
        "top_5_probability": probabilities["top_5"]["probability"],
        "expected_rank": float(np.mean(1 + higher)),
        "guaranteed_rank_one": False,
        "calibration_status": "UNCALIBRATED_UNTIL_OBSERVED_CONTEST_FIELDS_AND_OUTCOMES_EVALUATED",
        "limitations": ["Conditional estimate, not a probability guarantee or official contest result",
                        "Opponent entries and forecast cutoff are caller-supplied; completeness is not independently verified",
                        "Monte Carlo error excludes model, ownership and field-sampling uncertainty"],
    }


def calibration(records, bins=10):
    """Evaluate frozen predictions against complete observed leaderboards."""
    if type(bins) is not int or not 1 <= bins <= 100:
        raise ValueError("Calibration bins must be 1-100")
    sole_grouped = [[] for _ in range(bins)]
    tied_grouped = [[] for _ in range(bins)]
    sole_absolute, sole_squared, tied_absolute, tied_squared, sole, tied = [], [], [], [], [], []
    for row in records:
        if not isinstance(row, dict) or set(row) != {"forecast_id", "forecast_sha256", "forecast_cutoff", "field_observed_at",
                                                   "result_observed_at", "predicted_sole_probability",
                                                   "predicted_tied_probability", "actual_score",
                                                   "opponent_actual_scores", "result_source"}:
            raise ValueError("Exact frozen prediction and observed contest evidence required")
        if not isinstance(row["result_source"], str) or not row["result_source"].strip():
            raise ValueError("Observed contest result source required")
        if (not isinstance(row["forecast_id"], str) or not row["forecast_id"]
                or not isinstance(row["forecast_sha256"], str) or len(row["forecast_sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in row["forecast_sha256"])):
            raise ValueError("Immutable forecast identity and content digest required")
        if _timestamp(row["field_observed_at"]) >= _timestamp(row["forecast_cutoff"]):
            raise ValueError("Forecast field evidence chronology violated")
        if _timestamp(row["forecast_cutoff"]) >= _timestamp(row["result_observed_at"]):
            raise ValueError("Observed outcome must follow forecast cutoff")
        p = _points(row["predicted_sole_probability"])
        q = _points(row["predicted_tied_probability"])
        if not (0 <= p <= 1 and 0 <= q <= 1 and p + q <= 1 + 1e-12):
            raise ValueError("Invalid predicted rank probabilities")
        score = _points(row["actual_score"])
        opponents = row["opponent_actual_scores"]
        if not isinstance(opponents, list) or not opponents:
            raise ValueError("Complete opponent actual scores required")
        values = [_points(v) for v in opponents]
        higher = sum(v > score for v in values)
        equal = sum(v == score for v in values)
        is_sole = float(higher == 0 and equal == 0)
        is_tied = float(higher == 0 and equal > 0)
        sole.append(is_sole); tied.append(is_tied)
        sole_absolute.append(abs(p - is_sole)); sole_squared.append((p - is_sole) ** 2)
        tied_absolute.append(abs(q - is_tied)); tied_squared.append((q - is_tied) ** 2)
        sole_grouped[min(bins - 1, int(p * bins))].append((p, is_sole))
        tied_grouped[min(bins - 1, int(q * bins))].append((q, is_tied))
    if not sole:
        raise ValueError("Observed contest records required")
    def reliability(groups):
        return [{"count": len(rows), "predicted_mean": float(np.mean([r[0] for r in rows])),
                 "observed_rate": float(np.mean([r[1] for r in rows]))} for rows in groups if rows]
    return {"schema_version": "disha.contest.rank-calibration.v1", "contests": len(sole),
            "sole_rank_one_brier": float(np.mean(sole_squared)), "tied_first_brier": float(np.mean(tied_squared)),
            "sole_mean_absolute_calibration_error": float(np.mean(sole_absolute)),
            "tied_mean_absolute_calibration_error": float(np.mean(tied_absolute)),
            "observed_sole_rank_one_rate": float(np.mean(sole)), "observed_tied_first_rate": float(np.mean(tied)),
            "sole_bins": reliability(sole_grouped), "tied_bins": reliability(tied_grouped), "qualified": False,
            "status": "DESCRIPTIVE_ONLY_UNTIL_FROZEN_COHORT_SAMPLE_AND_ACCEPTANCE_GATES_PASS",
            "limitations": ["Complete observed fields are required; missing opponents are not substituted",
                            "No automatic production promotion or probability guarantee"]}
