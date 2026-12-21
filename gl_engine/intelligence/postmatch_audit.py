"""Input-driven outcome reconciliation, separated from pre-lock forecasting.

Accepts a platform screenshot evidence JSON (or normalized equivalent), with
unmultiplied actual points. No league, player, lineup, or result is embedded.
A reference lineup is caller-selected, not presumed an independently verified
contest winner. Missing forecasts/results are never converted to zero.
"""
import argparse
from collections import defaultdict
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path

from .contest_outcome import points, timestamp


def _forecast_points(value):
    # Model expectations can have arbitrary decimal precision; observed
    # platform scores still use the strict points() parser.
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("Numeric forecast points required")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid forecast points") from exc
    if not result.is_finite() or abs(result) > 10_000_000:
        raise ValueError("Invalid bounded forecast points")
    return result


def audit_snapshot(evidence, reference_id, *, frozen_forecast=None):
    players = evidence["players"]
    ids = [p.get("player_id", p.get("name_as_shown")) for p in players]
    if any(not isinstance(p, str) or not p for p in ids) or len(set(ids)) != len(ids):
        raise ValueError("Distinct player IDs required; ambiguous names must be resolved")
    by_id = dict(zip(ids, players))
    actual = {pid: points(p["post_match_unmultiplied_points"])
              for pid, p in by_id.items()
              if p.get("post_match_unmultiplied_points") is not None}
    lineups = {}
    for row in evidence["lineups"]:
        name, selected, captain, vice = row["id"], row["players"], row["c"], row["vc"]
        if (not isinstance(name, str) or not name or name in lineups
                or len(selected) != 11 or len(set(selected)) != 11
                or captain == vice or captain not in selected or vice not in selected):
            raise ValueError("Invalid distinct XI or C/VC")
        if any(pid not in actual for pid in selected):
            raise ValueError("Missing actual fantasy points for selected player")
        base = sum(actual[pid] for pid in selected)
        c_bonus, vc_bonus = actual[captain], actual[vice] * Decimal("0.5")
        total = base + c_bonus + vc_bonus
        if total != points(row["displayed"]):
            raise ValueError("Displayed lineup score contradicts recomputation")
        lineups[name] = {"selected": selected, "captain": captain, "vice": vice,
                         "base": base, "c_bonus": c_bonus, "vc_bonus": vc_bonus, "total": total}
    if reference_id not in lineups:
        raise ValueError("Explicit observed reference lineup required")
    ref = lineups[reference_id]
    comparisons = {}
    for name, row in lineups.items():
        if name == reference_id:
            continue
        missed = sorted(set(ref["selected"]) - set(row["selected"]))
        extra = sorted(set(row["selected"]) - set(ref["selected"]))
        base_gap = ref["base"] - row["base"]
        c_gap, vc_gap = ref["c_bonus"] - row["c_bonus"], ref["vc_bonus"] - row["vc_bonus"]
        gap = ref["total"] - row["total"]
        assert base_gap + c_gap + vc_gap == gap
        comparisons[name] = {"base_gap": float(base_gap), "captain_bonus_gap": float(c_gap),
                             "vice_bonus_gap": float(vc_gap), "total_gap": float(gap),
                             "reference_only_players": [{"id": p, "actual": float(actual[p])} for p in missed],
                             "selected_only_players": [{"id": p, "actual": float(actual[p])} for p in extra]}
    forecast = {"status": "NO_MATCHING_FROZEN_PRE_LOCK_FORECAST",
                "note": "Historical app displayed points are not model predictions."}
    if frozen_forecast is not None:
        if (not evidence.get("match_id") or frozen_forecast.get("match_id") != evidence["match_id"]
                or not frozen_forecast.get("forecast_id") or not frozen_forecast.get("source_revision")
                or not timestamp(frozen_forecast["recorded_at"]) < timestamp(evidence["contest_lock_at"])
                < timestamp(evidence["result_at"])):
            raise ValueError("Matched forecast identity and pre-lock chronology required")
        estimates = frozen_forecast["player_points"]
        if not isinstance(estimates, dict) or not set(estimates) <= set(by_id):
            raise ValueError("Forecast player IDs must match the observed roster")
        paired = sorted(set(estimates) & set(actual))
        if not paired:
            raise ValueError("No paired actual and forecast points")
        errors = [{"id": pid, "role": by_id[pid].get("platform_role"),
                   "actual": float(actual[pid]), "predicted": float(_forecast_points(estimates[pid])),
                   "prediction_minus_actual": float(_forecast_points(estimates[pid]) - actual[pid])}
                  for pid in paired]
        groups = defaultdict(list)
        for row in errors:
            groups[row["role"] or "UNKNOWN"].append(row["prediction_minus_actual"])
        def summary(vals):
            return {"n": len(vals), "mae": sum(abs(x) for x in vals)/len(vals),
                    "bias": sum(vals)/len(vals),
                    "rmse": math.sqrt(sum(x*x for x in vals)/len(vals))}
        forecast = {"status": "PAIRED_CALLER_ATTESTED_PRE_LOCK_FORECAST",
                    "forecast_id": frozen_forecast["forecast_id"],
                    "source_revision": frozen_forecast["source_revision"],
                    "observed_players": len(actual), "paired_players": len(paired),
                    "unpaired_observed_players": sorted(set(actual)-set(estimates)),
                    "summary": summary([r["prediction_minus_actual"] for r in errors]),
                    "by_role": {role: summary(vals) for role, vals in groups.items()},
                    "players": errors, "source_independently_verified": False}
    return {"schema": "disha.postmatch.diagnostic.v1",
            "evidence_source": evidence.get("source"),
            "reference_id": reference_id, "roster_count": len(ids),
            "actual_player_count": len(actual),
            "lineup_points": {k: {"base": float(v["base"]), "captain_bonus": float(v["c_bonus"]),
                                  "vice_bonus": float(v["vc_bonus"]), "total": float(v["total"])}
                              for k, v in lineups.items()},
            "comparisons": comparisons, "forecast_error": forecast,
            "rank_calibration_status": "NOT_ESTABLISHED_BY_LINEUP_SCORE_COMPARISON",
            "eligible_as_pre_match_feature": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--forecast", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.evidence.read_bytes()
    forecast = json.loads(args.forecast.read_bytes()) if args.forecast else None
    report = audit_snapshot(json.loads(raw), args.reference, frozen_forecast=forecast)
    report["evidence_sha256"] = hashlib.sha256(raw).hexdigest()
    if args.forecast:
        report["forecast_sha256"] = hashlib.sha256(args.forecast.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()

