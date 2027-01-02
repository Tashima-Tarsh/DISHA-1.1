"""Honest prospective rank-probability calibration evaluator.

Evaluates frozen pre-lock forecast JSON records paired with actual post-match
finishing ranks. Refuses to certify ``prospective_rank_probability_calibrated``
unless at least ``min_fixtures`` distinct fixtures have immutable pre-lock
timestamps, SHA-256 digests, valid base-rate probabilities, and beat the
uniform base-rate baseline on Brier score and log loss across evaluated tiers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

TIERS: tuple[tuple[str, str, int], ...] = (
    ("rank1", "rank1_prob", 1),
    ("top5", "top5_prob", 5),
    ("top10", "top10_prob", 10),
    ("top100", "top100_prob", 100),
)


def _parse_ts(val: str | None) -> datetime | None:
    if not val or not isinstance(val, str):
        return None
    s = val.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def _verify_digest(record: Mapping[str, Any]) -> bool:
    digest = record.get("forecast_sha256")
    if not isinstance(digest, str) or len(digest) != 64:
        return False
    body = {k: v for k, v in record.items() if k != "forecast_sha256"}
    expected = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return digest == expected


def evaluate_pairs(
    pairs: Sequence[Mapping[str, Any]],
    *,
    min_fixtures: int = 10,
    max_ratio_deviation: float = 0.50,
) -> dict[str, Any]:
    """Run strict, honest Brier + log-loss + base-rate calibration checks.

    Each element of ``pairs`` must have ``prelock`` (forecast record dict) and
    ``actual_rank`` (int >= 1).
    """
    valid: list[tuple[Mapping[str, Any], int, int]] = []
    rejected: list[dict[str, str]] = []
    seen_fixtures: set[str] = set()

    for idx, item in enumerate(pairs):
        pre = item.get("prelock") or {}
        actual_rank = item.get("actual_rank")
        mid = str(pre.get("match_id") or f"pair_{idx}")
        if not isinstance(pre, Mapping):
            rejected.append({"match_id": mid, "reason": "missing_prelock_dict"})
            continue
        if not isinstance(actual_rank, int) or actual_rank < 1:
            rejected.append({"match_id": mid, "reason": "invalid_actual_rank"})
            continue
        spots = pre.get("contest_spots")
        if not isinstance(spots, int) or spots < 100 or actual_rank > spots:
            rejected.append({"match_id": mid, "reason": "invalid_contest_spots"})
            continue
        if not _verify_digest(pre):
            rejected.append({"match_id": mid, "reason": "invalid_or_missing_sha256"})
            continue
        cap_ts = _parse_ts(pre.get("captured_at_utc"))
        lock_ts = _parse_ts(pre.get("lock_at_utc"))
        if cap_ts is None or lock_ts is None or cap_ts >= lock_ts:
            rejected.append({"match_id": mid, "reason": "prelock_chronology_unverified"})
            continue
        if any(pre.get(prob_key) is None for _, prob_key, _ in TIERS):
            rejected.append({"match_id": mid, "reason": "missing_probability_fields"})
            continue
        probs = [float(pre[prob_key]) for _, prob_key, _ in TIERS]
        if any(not math.isfinite(p) or p <= 0.0 or p >= 1.0 for p in probs):
            rejected.append({"match_id": mid, "reason": "out_of_range_probability"})
            continue
        if not all(probs[i] <= probs[i + 1] + 1e-12 for i in range(len(probs) - 1)):
            rejected.append({"match_id": mid, "reason": "non_monotonic_probabilities"})
            continue
        if mid in seen_fixtures:
            rejected.append({"match_id": mid, "reason": "duplicate_fixture"})
            continue
        seen_fixtures.add(mid)
        valid.append((pre, actual_rank, spots))

    tier_metrics: dict[str, Any] = {}
    all_tiers_ok = len(valid) >= min_fixtures
    eps = 1e-15
    for tier, prob_key, cutoff in TIERS:
        if not valid:
            tier_metrics[tier] = {"n": 0, "passed": False}
            all_tiers_ok = False
            continue
        pred_sum = 0.0
        obs_sum = 0
        brier_sum = 0.0
        base_brier_sum = 0.0
        ll_sum = 0.0
        base_ll_sum = 0.0
        for pre, actual_rank, spots in valid:
            p = min(1.0 - eps, max(eps, float(pre[prob_key])))
            b = min(1.0 - eps, max(eps, float(cutoff) / float(spots)))
            y = 1.0 if actual_rank <= cutoff else 0.0
            pred_sum += p
            obs_sum += int(y)
            brier_sum += (p - y) ** 2
            base_brier_sum += (b - y) ** 2
            ll_sum += -(y * math.log(p) + (1.0 - y) * math.log(1.0 - p))
            base_ll_sum += -(y * math.log(b) + (1.0 - y) * math.log(1.0 - b))
        n = len(valid)
        brier = brier_sum / n
        base_brier = base_brier_sum / n
        ll = ll_sum / n
        base_ll = base_ll_sum / n
        # Refuse severe probability inflation (e.g. 90x-390x case-control bugs).
        inflation_ok = pred_sum <= max(obs_sum, cutoff / max(1, min(s for _, _, s in valid)) * n) * (1.0 + max_ratio_deviation) + 0.5
        passed = (brier <= base_brier + 1e-12) and (ll <= base_ll + 1e-12) and inflation_ok
        if not passed:
            all_tiers_ok = False
        tier_metrics[tier] = {
            "n": n,
            "observed": obs_sum,
            "predicted_expected": round(pred_sum, 6),
            "brier": brier,
            "baseline_brier": base_brier,
            "log_loss": ll,
            "baseline_log_loss": base_ll,
            "inflation_ok": bool(inflation_ok),
            "passed": bool(passed),
        }

    return {
        "schema": "disha.prospective-calibration-audit.v1",
        "min_fixtures_required": int(min_fixtures),
        "valid_distinct_fixtures": len(valid),
        "rejected_count": len(rejected),
        "rejected": rejected,
        "metrics_by_tier": tier_metrics,
        "prospective_rank_probability_calibrated": bool(all_tiers_ok and len(valid) >= min_fixtures),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate frozen pre-lock probability records honestly.")
    ap.add_argument("--input", type=Path, required=True, help="JSON file containing list of {prelock, actual_rank}")
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--min-fixtures", type=int, default=10)
    args = ap.parse_args()
    pairs = json.loads(args.input.read_text(encoding="utf-8"))
    report = evaluate_pairs(pairs, min_fixtures=args.min_fixtures)
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
