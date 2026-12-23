"""Chronological venue target extraction, shrinkage and walk-forward evaluation."""
from collections import defaultdict
from datetime import date
import math

from .delivery import format_phase


PHASES = ("POWERPLAY", "MIDDLE", "DEATH")


def get_phase_for_over(over_num):
    if type(over_num) is not int or over_num < 0:
        raise ValueError("Over must be a nonnegative integer")
    return format_phase(over_num, "T20")


def get_bowling_style_category(bowler_style):
    if not isinstance(bowler_style, str):
        return "unknown"
    value = bowler_style.casefold()
    if "spin" in value or "orthodox" in value:
        return "spin"
    if "pace" in value or "fast" in value or "medium" in value:
        return "pace"
    return "unknown"


def _empty_stats():
    return {"legal_balls": 0, "runs": 0, "wickets": 0, "boundaries": 0, "extras": 0}


def _add(target, delivery, over):
    runs = delivery.get("runs", {})
    extras = delivery.get("extras", {})
    target["legal_balls"] += int(not extras.get("wides") and not extras.get("noballs"))
    target["runs"] += runs.get("total", 0)
    target["extras"] += runs.get("extras", 0)
    target["wickets"] += len(delivery.get("wickets", []))
    target["boundaries"] += int(runs.get("batter") in (4, 6) and not runs.get("non_boundary", False))
    if "overs" in target:
        target["overs"].add(over)


def _deliveries(innings):
    for over in innings.get("overs", []):
        for delivery in over.get("deliveries", []):
            yield over["over"], delivery


class VenueTargets:
    def __init__(self, docs, style_map=None):
        self.docs = list(docs)
        self.style_map = style_map or {}

    def match_targets(self, doc):
        info = doc.get("info", {})
        venue = info.get("venue", "Unknown")
        dates = info.get("dates", [])
        if not dates:
            raise ValueError("Venue match date required")
        day = max(date.fromisoformat(value) for value in dates).isoformat()
        innings = doc.get("innings", [])
        result = {"date": day, "venue": venue, "train": False, "holdout": False}
        totals = []
        for index, innings_record in enumerate(innings):
            if innings_record.get("super_over"):
                continue
            phase = {name: _empty_stats() | {"overs": set()} for name in PHASES}
            style = {name: _empty_stats() for name in ("pace", "spin", "unknown")}
            deliveries = list(_deliveries(innings_record))
            for over, delivery in deliveries:
                _add(phase[get_phase_for_over(over)], delivery, over)
                bowler = delivery.get("bowler")
                category = get_bowling_style_category(self.style_map.get(bowler))
                _add(style[category], delivery, over)
            total = sum(value["runs"] for value in phase.values())
            wickets = sum(value["wickets"] for value in phase.values())
            legal = sum(value["legal_balls"] for value in phase.values())
            totals.append(total)
            row = {
                "total": total, "wickets": legal and wickets or wickets,
                "balls_faced": legal,
                **{name.lower(): {key: value for key, value in values.items() if key != "overs"}
                   for name, values in phase.items()},
                **style,
            }
            if index == 0:
                first30, first60 = _empty_stats(), _empty_stats()
                legal_count = 0
                for over, delivery in deliveries:
                    legal_count += int(not delivery.get("extras", {}).get("wides") and not delivery.get("extras", {}).get("noballs"))
                    if legal_count <= 30:
                        _add(first30, delivery, over)
                    if legal_count <= 60:
                        _add(first60, delivery, over)
                row["first30"] = first30
                row["first60"] = first60
                result["first_innings"] = row
            elif index == 1:
                row["target"] = totals[0] + 1
                result["second_innings"] = row
        # Expose first innings' descriptive venue buckets for compatibility.
        first = result.get("first_innings", {})
        for key in ("first30", "first60", "powerplay", "middle", "death", "pace", "spin", "unknown"):
            if key in first:
                result[key] = first[key]
        return result

    def extract_venue_targets(self):
        if not self.docs:
            return {"status": "EMPTY_DOCS", "venues": {}, "aggregates": {}}
        venues = defaultdict(lambda: {
            "first30": _empty_stats(), "first60": _empty_stats(),
            "first_innings": {"total": 0, "balls_faced": 0, "wickets": 0},
            "second_innings": {"target": None, "score": 0, "balls_faced": 0, "wickets": 0},
            **{phase.lower(): _empty_stats() for phase in PHASES},
            **{style: _empty_stats() for style in ("pace", "spin", "unknown")},
        })
        matches = [self.match_targets(doc) for doc in self.docs]
        for match in matches:
            venue = venues[match["venue"]]
            for key in ("first30", "first60", "powerplay", "middle", "death", "pace", "spin", "unknown"):
                if key in match:
                    for field in _empty_stats():
                        venue[key][field] += match[key][field]
            first = match.get("first_innings")
            if first:
                for key in ("total", "balls_faced", "wickets"):
                    venue["first_innings"][key] += first[key]
            second = match.get("second_innings")
            if second:
                venue["second_innings"]["target"] = second["target"]
                venue["second_innings"]["score"] += second["total"]
                venue["second_innings"]["balls_faced"] += second["balls_faced"]
                venue["second_innings"]["wickets"] += second["wickets"]
        aggregates = {}
        for name in ("first30", "first60", "powerplay", "middle", "death", "pace", "spin", "unknown"):
            legal = sum(row[name]["legal_balls"] for row in venues.values())
            runs = sum(row[name]["runs"] for row in venues.values())
            wickets = sum(row[name]["wickets"] for row in venues.values())
            aggregates[name] = {"legal_balls": legal, "runs_per_ball": runs / legal if legal else None,
                                "wickets_per_ball": wickets / legal if legal else None}
        return {"status": "OK", "venues": dict(venues), "aggregates": aggregates}

    def walk_forward_evaluation(self):
        """Predict each later match using strictly earlier matches only."""
        matches = sorted((self.match_targets(doc) for doc in self.docs), key=lambda row: (row["date"], row["venue"]))
        rows = []
        for index, match in enumerate(matches):
            if not match.get("first_innings"):
                continue
            match = dict(match)
            match["train"] = index < len(matches) - 1
            match["holdout"] = index == len(matches) - 1
            if index:
                prior = matches[:index]
                model = _fit_first_innings_totals(prior)
                actual = match["first_innings"]["total"]
                venue_prediction = model["venue_estimates"].get(match["venue"], model["overall_baseline"])
                match["mae"] = abs(actual - venue_prediction)
                match["baseline_mae"] = abs(actual - model["overall_baseline"])
                match["predicted"] = venue_prediction
                match["baseline_predicted"] = model["overall_baseline"]
                match["actual_score"] = actual
                match["prediction_scope"] = "FIRST_INNINGS_TOTAL_PRIOR_VENUE_SHRINKAGE"
            rows.append(match)
        if not rows:
            return {"status": "EMPTY_DOCS", "targets": []}
        evaluated = [row for row in rows if "mae" in row]
        return {"status": "OK", "targets": rows,
                "evaluation": {"matches": len(evaluated),
                               "mae": _mean([row["mae"] for row in evaluated]),
                               "baseline_mae": _mean([row["baseline_mae"] for row in evaluated]),
                               "rmse": _rmse([row["actual_score"] - row["predicted"] for row in evaluated])}}


def _mean(values):
    return sum(values) / len(values) if values else None


def _rmse(values):
    values = list(values)
    return math.sqrt(sum(value * value for value in values) / len(values)) if values else None


def compute_venue_shrinkage(venue_data, prior_matches=2.0):
    """Return sample-supported venue weight in [0,1]."""
    if not venue_data:
        return None
    groups = defaultdict(list)
    for row in venue_data:
        groups[row["venue"]].append(float(row["value"]))
    # Preserve the legacy single-observation/no-shrinkage helper contract.
    if len(venue_data) == 1:
        return 1.0
    n = len(venue_data)
    return n / (n + prior_matches)


def _fit_first_innings_totals(matches, prior_matches=2.0):
    grouped = defaultdict(list)
    for match in matches:
        if match.get("first_innings"):
            grouped[match["venue"]].append(float(match["first_innings"]["total"]))
    all_values = [value for values in grouped.values() for value in values]
    baseline = _mean(all_values)
    estimates, factors = {}, {}
    for venue, values in grouped.items():
        weight = len(values) / (len(values) + prior_matches)
        factors[venue] = weight
        estimates[venue] = baseline + weight * (_mean(values) - baseline)
    return {"status": "OK", "overall_baseline": baseline,
            "venue_estimates": estimates, "shrinkage_factors": factors}


def fit_venue_hierarchical_model(docs):
    if not docs:
        return {"status": "EMPTY_DOCS", "overall_baseline": None,
                "venue_estimates": {}, "shrinkage_factors": {}}
    matches = [VenueTargets([]).match_targets(doc) for doc in docs]
    return _fit_first_innings_totals(matches)


def evaluate_venue_targets(docs, target="first_innings_total", prior_matches=2.0):
    """Target-specific chronological MAE/RMSE versus no-venue baseline."""
    rows = [VenueTargets([]).match_targets(doc) for doc in docs]
    grouped = defaultdict(list)
    for row in rows:
        if target == "first_innings_total" and row.get("first_innings"):
            value = row["first_innings"]["total"]
        elif target in ("first30_runs", "first60_runs") and row.get(target.split("_")[0]):
            value = row[target.split("_")[0]]["runs"]
        else:
            continue
        grouped[row["venue"]].append((row["date"], value))
    observations = [(day, venue, value) for venue, values in grouped.items() for day, value in values]
    observations.sort()
    errors, baseline_errors = [], []
    for index, (_, venue, actual) in enumerate(observations):
        if not index:
            continue
        prior = observations[:index]
        all_values = [row[2] for row in prior]
        baseline = _mean(all_values)
        venue_values = [row[2] for row in prior if row[1] == venue]
        weight = len(venue_values) / (len(venue_values) + prior_matches)
        prediction = baseline + weight * (_mean(venue_values) - baseline) if venue_values else baseline
        errors.append(prediction - actual)
        baseline_errors.append(baseline - actual)
    return {"target": target, "observations": len(errors),
            "mae": _mean([abs(value) for value in errors]),
            "rmse": _rmse(errors),
            "baseline_mae": _mean([abs(value) for value in baseline_errors]),
            "baseline_rmse": _rmse(baseline_errors)}
