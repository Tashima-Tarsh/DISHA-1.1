"""Pre-match calibration for full-match delivery scoring and dismissal rates."""
import numpy as np
from .delivery import OUTCOMES, format_phase


def estimate_phase_targets(documents, *, match_format="T20"):
    """Estimate only from explicitly supplied pre-cutoff historical documents."""
    from .delivery import classify
    rates = {}
    for phase in ("POWERPLAY", "MIDDLE", "DEATH"):
        runs = legal = wickets = 0
        for document in documents:
            if document["info"].get("match_type") != match_format:
                continue
            for innings in document.get("innings", []):
                if innings.get("super_over"):
                    continue
                for over in innings.get("overs", []):
                    if format_phase(over["over"], match_format) != phase:
                        continue
                    for row in over.get("deliveries", []):
                        if classify(row) is None:
                            continue
                        runs += row["runs"]["total"]
                        legal += not (row.get("extras", {}).get("wides") or row.get("extras", {}).get("noballs"))
                        wickets += sum(w.get("kind") in {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
                                       for w in row.get("wickets", []))
        if legal == 0:
            raise ValueError("No calibration deliveries for " + phase)
        rates[phase] = {"expected_runs": runs / legal, "wicket_rate": wickets / legal, "legal_balls": legal}
    return rates


def calibrate_probabilities(probabilities, *, expected_runs, wicket_rate, strength=1.0):
    """Calibrate only pre-match expected scoring and dismissal rates.

    This is a research candidate; parameters must be estimated from training/
    calibration records, never from the held-out match.
    """
    p = np.asarray(probabilities, dtype=float).copy()
    if p.shape != (len(OUTCOMES),) or not np.isfinite(p).all() or (p < 0).any():
        raise ValueError("Invalid probabilities")
    if not np.isfinite(expected_runs) or expected_runs <= 0 or not 0 < wicket_rate < 1 or strength <= 0:
        raise ValueError("Invalid calibration targets")
    p /= p.sum()
    observed_runs = sum(runs * p[index] for index, runs in enumerate((0, 1, 2, 3, 4, 6)))
    if observed_runs <= 0:
        raise ValueError("Zero expected scoring rate")
    # A simple interpretable candidate: scale scoring classes and dismissal mass,
    # retaining the fitted conditional event shape for downstream comparison.
    # Correct the fitted probability mass itself rather than only scaling run
    # values. This preserves the event support while changing its mean.
    scoring = p.copy()
    scoring[6] = strength * wicket_rate + (1 - strength) * p[6]
    non_wicket = p[:6].copy()
    if non_wicket.sum() <= 0:
        raise ValueError("No non-wicket event support")
    non_wicket /= non_wicket.sum()
    observed = sum(runs * non_wicket[index] for index, runs in enumerate((0, 1, 2, 3, 4, 6)))
    target = expected_runs / (1 - scoring[6])
    if observed <= 0 or target <= 0:
        raise ValueError("Invalid scoring calibration")
    # Shift probability mass monotonically between low and high run outcomes.
    # This is deliberately simple and fitted only on calibration data.
    low = non_wicket[:3].sum()
    high = non_wicket[4:].sum()
    desired = min(max((target - observed) / max(1 - observed, 1e-9), -0.9), 0.9)
    if desired >= 0:
        scale = 1 + desired
        non_wicket[4:] *= scale
        non_wicket[:3] /= scale
    else:
        scale = 1 - desired
        non_wicket[:3] *= scale
        non_wicket[4:] /= scale
    non_wicket *= (1 - scoring[6])
    scoring[:6] = non_wicket
    scoring[7:] = p[7:]
    return scoring / scoring.sum()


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
