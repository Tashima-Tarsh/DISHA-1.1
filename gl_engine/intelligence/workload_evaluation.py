"""Legal-ball bowling workload aggregation and trajectory evaluation."""
from collections import Counter, defaultdict
import math

from .delivery import format_phase


PHASES = ("POWERPLAY", "MIDDLE", "DEATH")


def get_phase_for_over(over_num, match_format="T20"):
    if type(over_num) is not int or over_num < 0:
        raise ValueError("A nonnegative integer over number is required")
    if match_format == "HUNDRED":
        return "POWERPLAY" if over_num < 4 else "DEATH" if over_num >= 16 else "MIDDLE"
    if match_format == "TEST":
        return "POWERPLAY" if over_num < 80 else "MIDDLE"
    return format_phase(over_num, match_format)


def overs_to_legal_balls(overs):
    if isinstance(overs, bool) or not isinstance(overs, (int, float)) or not math.isfinite(overs) or overs < 0:
        raise ValueError("Overs must be finite and nonnegative")
    whole = math.floor(overs)
    balls = round((overs - whole) * 10)
    if balls > 5 or not math.isclose((overs - whole) * 10, balls, abs_tol=1e-7):
        raise ValueError("Cricket overs notation must have 0-5 residual balls")
    return whole * 6 + balls


def legal_balls_to_overs(legal_balls):
    if type(legal_balls) is not int or legal_balls < 0:
        raise ValueError("Legal balls must be a nonnegative integer")
    return legal_balls // 6 + (legal_balls % 6) / 10


def _validate_over_record(row):
    if not isinstance(row, (list, tuple)) or len(row) < 2 or type(row[0]) is not int or row[0] < 0 or not isinstance(row[1], str) or not row[1]:
        raise ValueError("Each workload trace requires over and bowler")
    return row[0], row[1]


def aggregate_phase_overs(bowler_overs, player_stats):
    """Aggregate actual legal-ball allocations by phase from the delivery ledger.

    ``player_stats`` alone has no phase evidence and is never proportionally
    allocated among phases. Its total legal balls is reconciled separately.
    """
    phase_counts = {phase: Counter() for phase in PHASES}
    for over, bowler in map(_validate_over_record, bowler_overs):
        phase_counts[get_phase_for_over(over, "T20")][bowler] += 1
    observed_totals = Counter({bowler: stats.get("legal_balls", 0) for bowler, stats in player_stats.items()})
    return {
        phase: {
            "predicted": dict(phase_counts[phase]),
            "actual": dict(observed_totals),
            "total_predicted": sum(phase_counts[phase].values()),
            "total_actual": sum(observed_totals.values()),
        } for phase in PHASES
    } | {"observed_legal_ball_totals": dict(observed_totals)}


def compute_phase_targets(bowler_overs, deliveries, match_format="T20"):
    """Compute runs, wickets and extras with extras excluded from legal-ball counts."""
    targets = {phase: {"legal_balls": 0, "runs": 0, "wickets": 0, "boundaries": 0, "extras": 0}
               for phase in PHASES}
    for delivery in deliveries:
        over = delivery.get("over")
        phase = get_phase_for_over(over, match_format)
        runs = delivery.get("runs", {})
        extras = delivery.get("extras", {})
        targets[phase]["runs"] += runs.get("total", 0)
        targets[phase]["extras"] += runs.get("extras", 0)
        targets[phase]["legal_balls"] += int(not extras.get("wides") and not extras.get("noballs"))
        wickets = delivery.get("wickets", [])
        targets[phase]["wickets"] += wickets if type(wickets) is int else len(wickets)
        targets[phase]["boundaries"] += int(runs.get("batter") in (4, 6) and not runs.get("non_boundary", False))
    return targets


def _error_summary(values):
    values = list(values)
    if not values:
        return {"mae": None, "rmse": None, "observations": 0}
    return {"mae": sum(abs(value) for value in values) / len(values),
            "rmse": math.sqrt(sum(value * value for value in values) / len(values)),
            "observations": len(values)}


def evaluate_workload_trajectories(trajectories, *, match_format="T20"):
    """Compare simulated and actual bowling allocations from observed traces.

    Each trajectory contains ``simulated`` and ``actual`` innings traces. Both
    must include ``bowling_overs`` and ``deliveries`` with ``legal_after``. This
    retains phase information and avoids inferring it from aggregate overs.
    """
    errors = defaultdict(list)
    phase_errors = defaultdict(list)
    bucket_hits = []
    violations = []
    rows = []
    total_errors = []
    for index, trajectory in enumerate(trajectories):
        simulated = _deliveries_allocations(trajectory["simulated"], match_format)
        actual = _deliveries_allocations(trajectory["actual"], match_format)
        for bowler in sorted(set(simulated) | set(actual)):
            pred = simulated.get(bowler, Counter())
            obs = actual.get(bowler, Counter())
            predicted_overs = sum(pred.values()) / 6
            actual_overs = sum(obs.values()) / 6
            error = predicted_overs - actual_overs
            errors[bowler].append(error)
            total_errors.append(error)
            bucket_hits.append(int(predicted_overs == actual_overs))
            phase_row = {}
            for phase in PHASES:
                difference = (pred[phase] - obs[phase]) / 6
                phase_errors[phase].append(difference)
                phase_row[phase.lower()] = {"predicted": pred[phase] / 6, "actual": obs[phase] / 6}
            rows.append({"trajectory": index, "bowler": bowler, "predicted": predicted_overs,
                         "actual": actual_overs, "error": error, "phases": phase_row})
            if sum(pred.values()) != sum(obs.values()):
                violations.append({"trajectory": index, "bowler": bowler,
                                   "predicted_legal_balls": sum(pred.values()),
                                   "actual_legal_balls": sum(obs.values())})
    return {
        "schema": "disha.bowling-workload-evaluation.v1",
        "overs": {bowler: _error_summary(values) for bowler, values in sorted(errors.items())},
        "overall_overs": _error_summary(total_errors),
        "phase": {phase.lower(): _error_summary(phase_errors[phase]) for phase in PHASES},
        "exact_overs_bucket_accuracy": sum(bucket_hits) / len(bucket_hits) if bucket_hits else None,
        "legal_violations": violations,
        "coverage": {"trajectories": len(trajectories), "evaluated_bowlers": len(errors)},
        "rows": rows,
    }


def _trace_allocations(trace, match_format):
    deliveries = trace.get("deliveries", [])
    by_over = {}
    for delivery in deliveries:
        if delivery.get("legal_after", 0) > delivery.get("legal_before", 0):
            legal = delivery["legal_after"]
            over = (legal - 1) // 6
            by_over[over] = delivery["bowler"]
    allocations = defaultdict(Counter)
    for over, bowler in sorted(by_over.items()):
        allocations[bowler][get_phase_for_over(over, match_format)] += 6
    return allocations


def _deliveries_allocations(trace, match_format):
    allocations = defaultdict(Counter)
    for delivery in trace.get("deliveries", []):
        if delivery.get("legal_after", 0) > delivery.get("legal_before", 0):
            over = (delivery["legal_after"] - 1) // 6
            allocations[delivery["bowler"]][get_phase_for_over(over, match_format)] += 1
    return allocations


class WorkloadEvaluator:
    """Compatibility wrapper for single-trace legal-ball reconciliation."""

    def __init__(self, bowler_overs, player_stats, exclude_no_history=True):
        self.bowler_overs = [_validate_over_record(row) for row in bowler_overs]
        self.player_stats = player_stats
        self.exclude_no_history = exclude_no_history

    def compare(self):
        trace_bowlers = {bowler for _, bowler in self.bowler_overs}
        stats_bowlers = set(self.player_stats)
        exclusions = sorted(bowler for bowler in trace_bowlers
                            if self.player_stats.get(bowler, {}).get("legal_balls", 0) == 0)
        bowlers = (trace_bowlers - set(exclusions)) if self.exclude_no_history else trace_bowlers | stats_bowlers
        overs, phase = {}, {name.lower(): {"predicted": 0, "actual": 0} for name in PHASES}
        phase_errors = defaultdict(list)
        violations = False
        for bowler in sorted(bowlers):
            predicted = sum(b == bowler for _, b in self.bowler_overs)
            actual = self.player_stats.get(bowler, {}).get("legal_balls", 0) / 6
            error = predicted - actual
            violations |= predicted * 6 != round(actual * 6)
            overs[bowler] = {"predicted": predicted, "actual": actual, "error": error,
                             "mae": abs(error), "rmse": abs(error), "bucket_accuracy": error == 0}
            actual_phase = {name.lower(): 0 for name in PHASES}
            for over, b in self.bowler_overs:
                if b == bowler:
                    phase_name = get_phase_for_over(over, "T20").lower()
                    phase[phase_name]["predicted"] += 1
                    phase[phase_name]["actual"] += 1
                    actual_phase[phase_name] += 1
            for name, values in actual_phase.items():
                phase_errors[name].append(values - actual)
        phase.update(_error_summary([value for values in phase_errors.values() for value in values]))
        return {"overs": overs, "phase": phase, "violations": violations,
                "exclusions": exclusions,
                "coverage": {"present_in_trace": trace_bowlers,
                             "in_stats_only": stats_bowlers - trace_bowlers}}
