"""Pre-match calibration for full-match delivery scoring and dismissal rates."""
from datetime import date
import numpy as np
from .delivery import OUTCOMES, format_phase


def phase_targets_from_artifact(artifact):
    """Preserve the training cutoff alongside phase rates for fixture checks."""
    if artifact.get("schema_version") != "disha.full-match.bbl.calibration.v1":
        raise ValueError("Unsupported BBL calibration artifact")
    cutoff = artifact.get("cutoff")
    if not isinstance(cutoff, str):
        raise ValueError("Calibration cutoff required")
    try:
        parsed = date.fromisoformat(cutoff)
    except ValueError as exc:
        raise ValueError("Invalid calibration cutoff") from exc
    targets = artifact.get("phase_targets")
    if not isinstance(targets, dict) or set(targets) != {"POWERPLAY", "MIDDLE", "DEATH"}:
        raise ValueError("Complete calibration phase targets required")
    for values in targets.values():
        if not isinstance(values, dict):
            raise ValueError("Invalid calibration phase target")
        runs, wicket = values.get("expected_runs"), values.get("wicket_rate")
        if (type(runs) not in (float, int) or not np.isfinite(runs) or runs < 0
                or type(wicket) not in (float, int) or not np.isfinite(wicket) or not 0 <= wicket <= 1):
            raise ValueError("Invalid calibration phase rates")
    return {**targets, "cutoff": parsed.isoformat()}


def estimate_phase_targets(documents, *, match_format="T20"):
    """Estimate only from explicitly supplied pre-cutoff historical documents.

    A single pass supports generators and mirrors delivery-model free-hit
    accounting: a bowler-credited wicket on a free hit is not a target event.
    """
    from .delivery import classify
    totals = {phase: {"runs": 0, "legal": 0, "wickets": 0}
              for phase in ("POWERPLAY", "MIDDLE", "DEATH")}
    allowed = ("T20", "IT20") if match_format == "T20" else (match_format,)
    for document in documents:
        if document["info"].get("match_type") not in allowed:
            continue
        for innings in document.get("innings", []):
            if innings.get("super_over"):
                continue
            free_hit = False
            for over in innings.get("overs", []):
                phase = format_phase(over["over"], match_format)
                target = totals[phase]
                for row in over.get("deliveries", []):
                    outcome = classify(row)
                    extras = row.get("extras", {})
                    if outcome is not None and not (free_hit and outcome == "WICKET"):
                        target["runs"] += row["runs"]["total"]
                        target["legal"] += not (extras.get("wides") or extras.get("noballs"))
                        target["wickets"] += int(outcome == "WICKET")
                    free_hit = "noballs" in extras or (free_hit and "wides" in extras)
    rates = {}
    for phase, values in totals.items():
        if values["legal"] == 0:
            raise ValueError("No calibration deliveries for " + phase)
        rates[phase] = {
            "expected_runs": values["runs"] / values["legal"],
            "wicket_rate": values["wickets"] / values["legal"],
            "legal_balls": values["legal"],
        }
    return rates


def calibrate_probabilities(probabilities, *, expected_runs, wicket_rate, strength=1.0):
    """Match feasible legal-ball moments without changing the extras mass.

    The nine-event contract assigns one run to a wide/no-ball, zero to a
    credited wicket, and 0/1/2/3/4/6 to legal non-wicket outcomes. Rates
    estimated by estimate_phase_targets have a *legal-ball* denominator.
    Interpolate in that same unit, not in physical-delivery probability mass.
    Preserve existing run-class support and clip unreachable run moments to
    its feasible range (e.g. a degenerate input with only dots).
    """
    p = np.asarray(probabilities, dtype=float).copy()
    if (p.shape != (len(OUTCOMES),) or not np.isfinite(p).all()
            or (p < 0).any() or p.sum() <= 0):
        raise ValueError("Invalid probabilities")
    if (not np.isfinite(expected_runs) or expected_runs < 0
            or not np.isfinite(wicket_rate) or not 0 <= wicket_rate <= 1
            or not np.isfinite(strength) or not 0 <= strength <= 1):
        raise ValueError("Invalid calibration targets")
    p /= p.sum()
    if strength == 0:
        return p
    run_values = np.asarray((0, 1, 2, 3, 4, 6), dtype=float)
    extras = p[7:].sum()
    legal = p[:7].sum()
    if legal <= 0:
        raise ValueError("No legal-ball event support")
    current_runs = (np.dot(run_values, p[:6]) + extras) / legal
    target_runs = (1 - strength) * current_runs + strength * expected_runs
    target_wickets = (1 - strength) * p[6] / legal + strength * wicket_rate
    wicket_mass = legal * target_wickets
    scoring_mass = legal - wicket_mass
    q = p[:6].copy()
    if scoring_mass > 0:
        if q.sum() <= 0:
            raise ValueError("No non-wicket legal-ball support")
        q /= q.sum()
        support = np.flatnonzero(q)
        low, high = support[0], support[-1]
        mean = float(np.dot(run_values, q))
        target = float(np.clip((target_runs * legal - extras) / scoring_mass,
                               run_values[low], run_values[high]))
        # A convex mixture with the appropriate extreme is exact, bounded,
        # and retains the relative shape of all unaffected run classes.
        if target > mean and run_values[high] > mean:
            weight = (target - mean) / (run_values[high] - mean)
            q *= 1 - weight
            q[high] += weight
        elif target < mean and run_values[low] < mean:
            weight = (mean - target) / (mean - run_values[low])
            q *= 1 - weight
            q[low] += weight
    else:
        q.fill(0)
    result = p.copy()
    result[:6] = scoring_mass * q
    result[6] = wicket_mass
    return result


class RateCalibratedDeliveryModel:
    """Wrap incumbent probabilities with a pre-estimated phase-rate calibration."""
    def __init__(self, incumbent, phase_targets, *, strength=1.0):
        self.incumbent = incumbent
        self.phase_targets = phase_targets
        self.strength = strength
        self.match_format = incumbent.match_format
        self.artifact = incumbent.artifact
        self.index = incumbent.index

    def __call__(self, *, phase, free_hit=False, **context):
        target = self.phase_targets.get(phase)
        p = self.incumbent(phase=phase, free_hit=free_hit, **context)
        if target is None or free_hit:
            return p
        return calibrate_probabilities(p, expected_runs=target["expected_runs"],
                                       wicket_rate=target["wicket_rate"], strength=self.strength)
