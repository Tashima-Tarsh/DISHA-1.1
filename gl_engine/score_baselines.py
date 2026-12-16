"""Historical innings-state forecasting with chronological, match-separated evaluation.

Research baselines only. No upstream source, static accuracy claim, or production
promotion is implied. Numeric overs use cricket over.ball notation.
"""
from datetime import date
import numpy as np


def innings_states(documents, *, match_format="T20", gender=None, competition=None):
    """Build pre-delivery first-innings state/target pairs from actual scorecards."""
    if isinstance(documents, dict):
        documents = documents.items()
    states = []
    seen = set()
    for match_id, document in documents:
        if match_id in seen:
            raise ValueError("Duplicate match identity")
        seen.add(match_id)
        info = document.get("info", {})
        if info.get("match_type") != match_format or (gender and info.get("gender") != gender):
            continue
        if competition is not None and info.get("event", {}).get("name") != competition:
            continue
        innings = [row for row in document.get("innings", []) if not row.get("super_over")]
        if len(innings) != 2 or not info.get("outcome", {}).get("winner") or info.get("outcome", {}).get("method"):
            continue
        first = innings[0]
        overs = info.get("overs", {"T20": 20, "ODI": 50}.get(match_format))
        if type(overs) is not int or overs <= 0:
            continue
        deliveries = [(over["over"], ball) for over in first.get("overs", []) for ball in over.get("deliveries", [])]
        totals = []
        for _, row in deliveries:
            runs = row["runs"]
            if runs["batter"] + runs["extras"] != runs["total"]:
                raise ValueError("Delivery total does not reconcile")
            totals.append(runs["total"])
        final = sum(totals)
        runs = legal = wickets = 0
        day = max(info["dates"])
        date.fromisoformat(day)
        for index, (_, row) in enumerate(deliveries):
            if legal >= overs * 6 or wickets >= 10:
                break
            # Observe the state before every sixth legal delivery, not the final ball.
            if legal and legal % 6 == 0:
                states.append({"match_id": match_id, "date": day, "runs": runs,
                               "wickets": wickets, "balls_bowled": legal, "final_total": final})
            extras = row.get("extras", {})
            runs += totals[index]
            legal += not (extras.get("wides") or extras.get("noballs"))
            wickets += sum(w.get("kind") not in {"retired hurt", "retired not out"} for w in row.get("wickets", []))
    states.sort(key=lambda row: (row["date"], row["match_id"], row["balls_bowled"]))
    return states


def evaluate_score_baselines(states, *, match_format="T20", maximum_overs=None):
    """Compare naive run-rate and pre-match venue-free mean on future match dates."""
    if match_format not in {"T20", "ODI"}:
        raise ValueError("Unsupported score-baseline format")
    overs = maximum_overs or (20 if match_format == "T20" else 50)
    dates = sorted({row["date"] for row in states})
    if len(dates) < 5:
        raise ValueError("At least five dates required")
    split = dates[len(dates) * 4 // 5]
    train = [row for row in states if row["date"] < split]
    test = [row for row in states if row["date"] >= split]
    if not train or not test or {row["match_id"] for row in train} & {row["match_id"] for row in test}:
        raise ValueError("Invalid chronological match separation")
    overall_mean = float(np.mean([row["final_total"] for row in {item["match_id"]: item for item in train}.values()]))
    results = {}
    for name in ("PRE_MATCH_TRAINING_MEAN", "CURRENT_RUN_RATE"):
        predictions = []
        for row in test:
            if name == "PRE_MATCH_TRAINING_MEAN":
                prediction = overall_mean
            else:
                prediction = row["runs"] / row["balls_bowled"] * overs * 6
            predictions.append({"match_id": row["match_id"], "date": row["date"],
                                "balls_bowled": row["balls_bowled"], "actual": row["final_total"],
                                "predicted": prediction})
        errors = np.array([row["predicted"] - row["actual"] for row in predictions], dtype=float)
        results[name] = {"observations": len(predictions), "matches": len({row["match_id"] for row in predictions}),
                         "mae": float(np.mean(np.abs(errors))), "rmse": float(np.sqrt(np.mean(errors ** 2))),
                         "bias": float(np.mean(errors))}
    return {"status": "CHRONOLOGICAL_SCORE_BASELINE_RESEARCH_NOT_PROMOTION", "split": split,
            "match_format": match_format, "train_matches": len({row["match_id"] for row in train}),
            "test_matches": len({row["match_id"] for row in test}), "training_mean_total": overall_mean,
            "baselines": results, "same_match_split": False, "calibrated": False,
            "attribution": "Cricsheet / Stephen Rushe; ODC-BY-1.0"}
