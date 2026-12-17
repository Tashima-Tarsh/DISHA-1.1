"""Full-match trajectory reconciliation and scientific outcome summaries."""
from collections import defaultdict
import numpy as np


def validate_trajectory(trace, player_stats, player_ids, match_format="T20"):
    """Reject internally inconsistent simulated scorecards."""
    limits={"T20":120,"IT20":120,"ODI":300}
    if match_format not in limits:
        raise ValueError("Only T20/IT20 and ODI trajectory accounting is supported")
    limit=limits[match_format]
    if len(trace) != 2 or len(player_ids)!=22 or len(set(player_ids)) != 22:
        raise ValueError("Two innings and 22 unique players required")
    total_points = {}
    for index, innings in enumerate(trace):
        side = "A" if index == 0 else "B"
        runs = innings["runs"]
        wickets = innings["wickets"]
        legal = innings["legal_balls"]
        if not isinstance(runs, int) or not isinstance(wickets, int) or not isinstance(legal, int):
            raise ValueError("Non-integer innings accounting")
        if runs < 0 or not 0 <= wickets <= 10 or not 0 <= legal <= limit:
            raise ValueError("Illegal innings totals")
        if legal < limit and wickets < 10 and side == "A":
            raise ValueError("Incomplete first innings without legal termination")
        if side == "B" and legal < limit and wickets < 10 and runs < trace[0]["runs"]:
            raise ValueError("Incomplete second innings")
        if wickets < 10 and legal < limit and side == "B" and runs < trace[0]["runs"] + 1:
            raise ValueError("Chase stopped without target, wickets or balls")
        for delivery in innings.get("deliveries", []):
            if delivery["runs_after"] < delivery["runs_before"]:
                raise ValueError("Negative run transition")
            if delivery["legal_after"] > delivery["legal_before"] + 1:
                raise ValueError("Multiple legal deliveries from one event")
            if delivery["wickets_after"] > delivery["wickets_before"] + 1:
                raise ValueError("Multiple wickets from one delivery")
            if delivery["legal_after"] > legal:
                raise ValueError("Legal delivery exceeds innings")
        if "deliveries" in innings and innings["deliveries"]:
            physical = len(innings["deliveries"])
            if physical < legal:
                raise ValueError("Physical deliveries cannot be fewer than legal")
            if legal != innings["deliveries"][-1]["legal_after"]:
                raise ValueError("Delivery ledger does not reconcile with legal count")
    if trace[1]["runs"] > trace[0]["runs"] + 6:
        raise ValueError("Chase overshot legal boundary outcome")
    if any(not np.isfinite(value) for stats in player_stats for value in stats.values() if isinstance(value, (int, float))):
        raise ValueError("Nonfinite player statistic")
    return True


def winner_probabilities(result):
    winners = result["winners"]
    n = len(winners)
    if not n:
        raise ValueError("No match outcomes")
    return {key: winners.count(key) / n for key in ("A", "B", "TIE")}


def outcome_metrics(predictions, outcomes):
    """Paired actual total/winner metrics with match-cluster bootstrap CI."""
    if len(predictions) != len(outcomes) or not predictions:
        raise ValueError("Paired predictions and outcomes required")
    rows = []
    for prediction, actual in zip(predictions, outcomes):
        totals = prediction["team_totals"]
        observed = actual["team_totals"]
        p = prediction["winner_probabilities"]
        actual_winner = actual["winner"]
        log_loss = -np.log(max(p.get(actual_winner, 0.0), 1e-15))
        brier = sum((p.get(w, 0.0) - (w == actual_winner)) ** 2 for w in ("A", "B", "TIE"))
        errors = [totals["A"]["mean"] - observed["A"], totals["B"]["mean"] - observed["B"]]
        rows.append({"match_id": actual["match_id"], "errors": errors,
                     "squared_error": np.mean(np.square(errors)), "winner_log_loss": log_loss, "winner_brier": brier})
    rng = np.random.default_rng(42)
    bootstrap = rng.choice([row["squared_error"] for row in rows], size=(2000, len(rows)), replace=True).mean(axis=1)
    return {"matches": len(rows),
            "team_total_mae": float(np.mean([abs(error) for row in rows for error in row["errors"]])),
            "team_total_rmse": float(np.sqrt(np.mean([row["squared_error"] for row in rows]))),
            "winner_log_loss": float(np.mean([row["winner_log_loss"] for row in rows])),
            "winner_brier": float(np.mean([row["winner_brier"] for row in rows])),
            "paired_mse_ci95": np.percentile(bootstrap, [2.5, 97.5]).tolist(), "rows": rows}


def calibration_summary(predicted_totals, actual_totals):
    if not predicted_totals or len(predicted_totals) != len(actual_totals):
        raise ValueError("Matched total predictions required")
    lower = np.array([p[0] for p in predicted_totals])
    upper = np.array([p[1] for p in predicted_totals])
    actual = np.asarray(actual_totals)
    return {"n": len(actual), "coverage_90": float(np.mean((actual >= lower) & (actual <= upper))),
            "mean_width": float(np.mean(upper - lower))}
