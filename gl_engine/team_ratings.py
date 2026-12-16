"""Chronological team-strength baseline using only prior match results.

This is a transparent Elo-family reference model, not a promoted match predictor.
"""
from datetime import date
import math


def _rows(documents, *, match_format, gender=None, competition=None):
    if isinstance(documents, dict):
        documents = documents.items()
    seen = set()
    result = []
    for match_id, document in documents:
        if not isinstance(match_id, str) or not match_id:
            raise ValueError("Match identity required")
        if match_id in seen:
            raise ValueError("Duplicate match identity")
        seen.add(match_id)
        info = document.get("info", {})
        dates = info.get("dates")
        if not isinstance(dates, list) or not dates:
            raise ValueError("Match date required")
        day = max(date.fromisoformat(value).isoformat() for value in dates)
        if info.get("match_type") != match_format or (gender is not None and info.get("gender") != gender):
            continue
        if competition is not None and info.get("event", {}).get("name") != competition:
            continue
        teams = info.get("teams")
        if not isinstance(teams, list) or len(teams) != 2 or len(set(teams)) != 2:
            raise ValueError("Exactly two teams required")
        result.append({"match_id": match_id, "date": day, "teams": teams,
                       "outcome": info.get("outcome", {}), "raw": document})
    result.sort(key=lambda row: (row["date"], row["match_id"]))
    return result


def evaluate_team_ratings(documents, *, match_format="T20", gender=None, competition=None,
                          k_factor=24.0, home_advantage=0.0):
    """Fit ratings forward once; later-dated matches are never used for earlier ones."""
    if not 0 < k_factor <= 100 or not 0 <= home_advantage <= 100:
        raise ValueError("Invalid rating configuration")
    rows = _rows(documents, match_format=match_format, gender=gender, competition=competition)
    dates = sorted({row["date"] for row in rows})
    if len(dates) < 5:
        raise ValueError("At least five match dates required")
    split = dates[len(dates) * 4 // 5]
    ratings, matches, predictions = {}, [], []
    frequency = {"wins": 0, "decided": 0}
    for current_date in dates:
        before_date = dict(ratings)
        day_updates = []
        for row in (row for row in rows if row["date"] == current_date):
            first, second = row["teams"]
            before_first, before_second = before_date.get(first, 1500.0), before_date.get(second, 1500.0)
            winner = row["outcome"].get("winner")
            expected = 1 / (1 + 10 ** ((before_second - before_first - home_advantage) / 400))
            observed = 1.0 if winner == first else 0.0 if winner == second else 0.5 if row["outcome"].get("result") == "tie" else None
            is_test = current_date >= split
            if winner in (first, second):
                frequency["decided"] += is_test
                frequency["wins"] += is_test and winner == first
                if is_test:
                    predictions.append({"match_id": row["match_id"], "date": row["date"],
                                        "first": first, "second": second, "winner": winner,
                                        "first_probability": expected, "first_observed": 1.0 if winner == first else 0.0})
                matches.append({"match_id": row["match_id"], "date": row["date"], "first": first, "second": second,
                                "winner": winner, "pre_match_ratings": {first: before_first, second: before_second},
                                "first_win_expectation": expected, "partition": "TEST" if is_test else "TRAIN"})
            if observed is not None and not is_test:
                day_updates.append((first, second, observed, expected))
        for first, second, observed, expected in day_updates:
            ratings[first] = ratings.get(first, 1500.0) + k_factor * (observed - expected)
            ratings[second] = ratings.get(second, 1500.0) - k_factor * (observed - expected)
    if not predictions:
        raise ValueError("No decided chronological holdout matches")
    baseline = frequency["wins"] / frequency["decided"] if frequency["decided"] else 0.5
    def metrics(key=None):
        scores = []
        for row in predictions:
            probability = row[key] if key else baseline
            observed = row["first_observed"]
            scores.append({"brier": (probability - observed) ** 2,
                           "log_loss": -math.log(max(probability if observed else 1 - probability, 1e-15))})
        return {"matches": len(scores), "brier": sum(row["brier"] for row in scores) / len(scores),
                "log_loss": sum(row["log_loss"] for row in scores) / len(scores)}
    return {"status": "CHRONOLOGICAL_BASELINE_RESEARCH_NOT_PROMOTION", "match_format": match_format,
            "split": split, "training_dates": len([day for day in dates if day < split]),
            "k_factor": k_factor, "home_advantage": home_advantage,
            "candidate": metrics("first_probability"), "incumbent_frequency": metrics(),
            "ratings": ratings, "matches": matches, "predictions": predictions,
            "same_day_updates": False, "calibrated": False,
            "attribution": "Cricsheet / Stephen Rushe; ODC-BY-1.0"}
