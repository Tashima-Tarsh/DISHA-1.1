"""Observed delivery-outcome estimates with explicit sample-size uncertainty."""
from .intelligence.delivery import CREDITED


def beta_interval(successes, trials, *, confidence=0.95):
    """Jeffreys interval; descriptive binomial uncertainty, not a forecast interval."""
    if any(type(value) is not int for value in (successes, trials)):
        raise ValueError("Outcome counts must be integers")
    if successes < 0 or trials < 0 or successes > trials:
        raise ValueError("Invalid outcome counts")
    if not isinstance(confidence, (int, float)) or not 0 < confidence < 1:
        raise ValueError("Confidence must be between zero and one")
    if not trials:
        return {"mean": None, "interval": None, "effective_sample": 0}
    from scipy.stats import beta
    alpha = (1 - confidence) / 2
    lower = 0.0 if successes == 0 else float(beta.ppf(alpha, successes + .5, trials - successes + .5))
    upper = 1.0 if successes == trials else float(beta.ppf(1 - alpha, successes + .5, trials - successes + .5))
    return {"mean": successes / trials, "interval": [lower, upper],
            "effective_sample": trials, "confidence": confidence,
            "method": "JEFFREYS_POSTERIOR_INTERVAL"}


def observed_outcome_rates(documents, *, before, match_format="T20", gender=None, competition=None):
    """Aggregate cutoff-safe boundary, dot and wicket events from Cricsheet."""
    from .observed_analytics import _registry, _runs, _scope, _regular_innings, _id
    if isinstance(documents, dict):
        documents = documents.items()
    counts = {"deliveries": 0, "dots": 0, "boundaries": 0, "batter_dismissals": 0,
              "bowler_credited_wickets": 0}
    matches = set()
    for match_id, document in documents:
        info = _scope(document, before=before, gender=gender, match_format=match_format, competition=competition)
        if info is None:
            continue
        _registry(info)
        _id(match_id)
        if match_id in matches:
            raise ValueError("Duplicate match identity")
        for innings in _regular_innings(document):
            for over in innings.get("overs", []):
                for delivery in over.get("deliveries", []):
                    batter_runs, extras, total = _runs(delivery)
                    if extras.get("wides") or extras.get("noballs"):
                        continue
                    counts["deliveries"] += 1
                    counts["dots"] += batter_runs == 0 and total == 0
                    counts["boundaries"] += batter_runs in (4, 6) and not delivery["runs"].get("non_boundary", False)
                    for wicket in delivery.get("wickets", []):
                        if wicket.get("kind") in {"retired hurt", "retired not out", "retired out"}:
                            continue
                        counts["batter_dismissals"] += 1
                        counts["bowler_credited_wickets"] += wicket.get("kind") in CREDITED
        matches.add(match_id)
    return {"status": "OBSERVED_HISTORICAL_RESEARCH", "before": before,
            "match_format": match_format, "matches": len(matches), **counts,
            "probabilities": {name: beta_interval(counts[key], counts["deliveries"])
                              for name, key in (("dot_ball", "dots"), ("boundary", "boundaries"),
                                                ("batter_dismissal", "batter_dismissals"),
                                                ("bowler_credited_wicket", "bowler_credited_wickets"))},
            "calibrated_forecast": False,
            "attribution": "Cricsheet / Stephen Rushe; ODC-BY-1.0"}
