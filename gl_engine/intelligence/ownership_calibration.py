"""Chronological ownership calibration, with a frozen pre-lock prior and held-out matches."""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import re


def _time(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("Timezone-aware evidence required")
    return t.astimezone(timezone.utc)


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _pct(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 100


def predict(candidate, prior_pct):
    """Inference for explicitly held-out-evaluated candidate; no automatic promotion."""
    if not _pct(prior_pct) or candidate.get("schema") != "disha.ownership-affine.v1":
        raise ValueError("Valid candidate and percentage required")
    a, b = candidate["intercept"], candidate["slope"]
    if not (math.isfinite(a) and math.isfinite(b) and 0 <= b <= 5):
        raise ValueError("Invalid calibration coefficients")
    return min(100.0, max(0.0, a + b * prior_pct))


def fit_ownership_candidate(rows):
    """Fit a bounded ridge-affine calibrator on earlier match groups only.

    Source and prior hashes bind caller-provided evidence; their provenance still
    requires independent verification before a candidate can enter production.
    """
    unique = {}
    rejected = 0
    fixture_locks = {}
    for row in rows:
        try:
            match, player = row["match_id"], row["player_id"]
            lock, prior_at, observed_at = map(_time, (row["contest_lock_at"], row["prior_frozen_at"], row["observed_at"]))
            prior, actual = row["prior_selection_pct"], row["selection_pct"]
            if not (isinstance(match,str) and match and isinstance(player,str) and player
                    and prior_at < observed_at < lock and _pct(prior) and _pct(actual)
                    and _sha(row["source_sha256"]) and _sha(row["prior_sha256"])):
                raise ValueError("Missing or non-pre-lock evidence")
            if match in fixture_locks and fixture_locks[match] != lock:
                raise RuntimeError("Conflicting contest lock for same match")
            fixture_locks[match] = lock
            key = (match, player)
            if key not in unique or unique[key][0] < observed_at:
                unique[key] = (observed_at, row)
        except (KeyError, TypeError, ValueError, AttributeError):
            rejected += 1
    groups = defaultdict(list)
    for (match, _), (_, row) in unique.items():
        groups[match].append(row)
    ordered = sorted((m for m in groups if len(groups[m]) >= 12),
                     key=lambda m: (fixture_locks[m], m))
    report = {"qualifying_matches": len(ordered), "qualifying_rows": sum(len(groups[m]) for m in ordered),
              "rejected_rows": rejected, "minimum_matches": 12, "minimum_players_per_match": 12}
    if len(ordered) < 12:
        return {**report,"status":"BLOCKED_INSUFFICIENT_PRELOCK_MATCHES","candidate":None}
    # Entire matches at exactly the same lock time belong on the same side.
    boundary = fixture_locks[ordered[-max(4, len(ordered)//3)]]
    train = [m for m in ordered if fixture_locks[m] < boundary]
    test = [m for m in ordered if fixture_locks[m] >= boundary]
    if len(train) < 8 or len(test) < 4:
        return {**report,"status":"BLOCKED_INSUFFICIENT_CHRONOLOGICAL_GROUPS","candidate":None}
    def weighted_mean(fn, ids):
        return sum(sum(fn(r) for r in groups[m])/len(groups[m]) for m in ids)/len(ids)
    x = lambda r: r["prior_selection_pct"]
    y = lambda r: r["selection_pct"]
    xbar, ybar = weighted_mean(x,train), weighted_mean(y,train)
    cov = weighted_mean(lambda r:(x(r)-xbar)*(y(r)-ybar),train)
    var = weighted_mean(lambda r:(x(r)-xbar)**2,train)
    # Fixed regularizer; no tuning against holdout labels.
    slope = min(5.0,max(0.0,cov/(var+1.0)))
    candidate = {"schema":"disha.ownership-affine.v1","intercept":ybar-slope*xbar,"slope":slope}
    def digest(ids):
        payload=[r for m in ids for r in sorted(groups[m],key=lambda r:r["player_id"])]
        return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    scores = {
        "baseline_mae":weighted_mean(lambda r:abs(x(r)-y(r)),test),
        "calibrated_mae":weighted_mean(lambda r:abs(predict(candidate,x(r))-y(r)),test),
        "baseline_mse":weighted_mean(lambda r:(x(r)-y(r))**2,test),
        "calibrated_mse":weighted_mean(lambda r:(predict(candidate,x(r))-y(r))**2,test),
    }
    improved = scores["calibrated_mae"] < scores["baseline_mae"] and scores["calibrated_mse"] < scores["baseline_mse"]
    return {**report,"status":"HELDOUT_BASELINE_IMPROVED" if improved else "HELDOUT_BASELINE_NOT_IMPROVED",
            "candidate":candidate,"train_matches":train,"holdout_matches":test,
            "train_sha256":digest(train),"holdout_sha256":digest(test),"metrics":scores,
            "production_eligible":False,"independent_source_verification_required":True}
